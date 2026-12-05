from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import RSVP, CampusLocation, Event, Post, Review, Skill, User


class ReviewTestCase(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", first_name="Hana", last_name="Host"
        )
        self.guest = User.objects.create_user(email="guest@example.com")
        self.stranger = User.objects.create_user(email="stranger@example.com")
        self.skill = Skill.objects.create(name="Guitar", category="Music")
        self.location = CampusLocation.objects.create(building="Milner Library", room="201")
        self.event = self.make_event(starts_at=timezone.now() - timedelta(hours=2))
        RSVP.objects.create(event=self.event, user=self.guest)
        self.review_url = reverse("review_event", args=[self.event.pk])
        self.event_url = self.event.get_absolute_url()
        self.profile_url = reverse("member_profile", args=[self.host.pk])

    def make_event(self, **kwargs):
        fields = {
            "author": self.host,
            "title": "Guitar basics",
            "content": "Bring a guitar.",
            "starts_at": timezone.now() + timedelta(days=7),
            "skill": self.skill,
            "location": self.location,
        }
        fields.update(kwargs)
        return Event.objects.create(**fields)


class ReviewModelTests(ReviewTestCase):
    def test_str(self):
        review = Review.objects.create(event=self.event, reviewer=self.guest, rating=4)
        self.assertEqual(str(review), "4 stars from guest@example.com on Guitar basics")

    def test_one_review_per_user_per_event(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=4)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(event=self.event, reviewer=self.guest, rating=2)

    def test_rating_must_be_1_to_5(self):
        for rating in [0, 6]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                Review.objects.create(event=self.event, reviewer=self.guest, rating=rating)

    def test_reputation_averages_all_of_the_hosts_events(self):
        second = self.make_event(title="Guitar 2", starts_at=timezone.now() - timedelta(days=1))
        Review.objects.create(event=self.event, reviewer=self.guest, rating=5)
        Review.objects.create(event=second, reviewer=self.guest, rating=4)
        Review.objects.create(event=second, reviewer=self.stranger, rating=2)
        reputation = Review.reputation_of(self.host)
        self.assertEqual(reputation["count"], 3)
        self.assertAlmostEqual(reputation["average"], 11 / 3)

    def test_reputation_with_no_reviews(self):
        self.assertEqual(Review.reputation_of(self.host), {"average": None, "count": 0})


class CanReviewTests(ReviewTestCase):
    def test_guest_can_review_after_event(self):
        self.assertTrue(self.event.can_be_reviewed_by(self.guest))

    def test_not_before_event(self):
        upcoming = self.make_event()
        RSVP.objects.create(event=upcoming, user=self.guest)
        self.assertFalse(upcoming.can_be_reviewed_by(self.guest))

    def test_not_without_rsvp(self):
        self.assertFalse(self.event.can_be_reviewed_by(self.stranger))
        self.assertFalse(self.event.can_be_reviewed_by(self.host))

    def test_not_twice(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=3)
        self.assertFalse(self.event.can_be_reviewed_by(self.guest))


class ReviewViewTests(ReviewTestCase):
    def test_saves_review_with_comment(self):
        self.client.force_login(self.guest)
        response = self.client.post(self.review_url, {"rating": 5, "comment": "Great teacher!"})
        self.assertRedirects(response, self.event_url)
        review = Review.objects.get()
        self.assertEqual(
            (review.reviewer, review.rating, review.comment), (self.guest, 5, "Great teacher!")
        )

    def test_comment_is_optional(self):
        self.client.force_login(self.guest)
        self.client.post(self.review_url, {"rating": 3, "comment": ""})
        self.assertEqual(Review.objects.get().comment, "")

    def test_rating_is_required(self):
        self.client.force_login(self.guest)
        response = self.client.post(self.review_url, {"comment": "No stars"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertFalse(Review.objects.exists())

    def test_rejects_rating_out_of_range(self):
        self.client.force_login(self.guest)
        self.client.post(self.review_url, {"rating": 6})
        self.assertFalse(Review.objects.exists())

    def test_cannot_review_twice(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=4)
        self.client.force_login(self.guest)
        response = self.client.post(self.review_url, {"rating": 1})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Review.objects.get().rating, 4)

    def test_cannot_review_without_rsvp(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.post(self.review_url, {"rating": 5}).status_code, 403)
        self.assertFalse(Review.objects.exists())

    def test_cannot_review_before_event(self):
        upcoming = self.make_event()
        RSVP.objects.create(event=upcoming, user=self.guest)
        self.client.force_login(self.guest)
        response = self.client.post(reverse("review_event", args=[upcoming.pk]), {"rating": 5})
        self.assertEqual(response.status_code, 403)

    def test_plain_post_gives_404(self):
        post = Post.objects.create(author=self.host, title="Not an event", content="Content")
        self.client.force_login(self.guest)
        response = self.client.post(reverse("review_event", args=[post.pk]), {"rating": 5})
        self.assertEqual(response.status_code, 404)

    def test_only_allows_post(self):
        self.client.force_login(self.guest)
        self.assertEqual(self.client.get(self.review_url).status_code, 405)

    def test_requires_login(self):
        response = self.client.post(self.review_url, {"rating": 5})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Review.objects.exists())


class EventPageReviewTests(ReviewTestCase):
    def test_guest_sees_form_after_event(self):
        self.client.force_login(self.guest)
        response = self.client.get(self.event_url)
        self.assertContains(response, f'action="{self.review_url}"')
        self.assertContains(response, "5 stars")

    def test_no_form_before_event(self):
        upcoming = self.make_event()
        RSVP.objects.create(event=upcoming, user=self.guest)
        self.client.force_login(self.guest)
        self.assertNotContains(self.client.get(upcoming.get_absolute_url()), "Review the host")

    def test_no_form_without_rsvp(self):
        self.client.force_login(self.stranger)
        self.assertNotContains(self.client.get(self.event_url), "Review the host")

    def test_shows_your_review_instead_of_form(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=4, comment="Fun!")
        self.client.force_login(self.guest)
        response = self.client.get(self.event_url)
        self.assertNotContains(response, f'action="{self.review_url}"')
        self.assertContains(response, "You gave the host 4 stars.")


class ReputationTests(ReviewTestCase):
    def test_profile_shows_average_and_count(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=5)
        RSVP.objects.create(event=self.event, user=self.stranger)
        Review.objects.create(event=self.event, reviewer=self.stranger, rating=4)
        self.client.force_login(self.stranger)
        response = self.client.get(self.profile_url)
        self.assertContains(response, "Reputation: 4.5 out of 5 stars")
        self.assertContains(response, "(2 reviews)")

    def test_profile_with_one_review(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=3)
        self.client.force_login(self.guest)
        response = self.client.get(self.profile_url)
        self.assertContains(response, "3.0 out of 5 stars")
        self.assertContains(response, "(1 review)")

    def test_profile_with_no_reviews(self):
        self.client.force_login(self.guest)
        self.assertContains(self.client.get(self.profile_url), "No reviews yet")


class CanBeReviewedByBasisPathTests(ReviewTestCase):
    """Basis path tests for Event.can_be_reviewed_by (SRS 3.1.29 Submit Event Review)."""

    # Basis path 1
    def test_not_before_event_starts(self):
        upcoming = self.make_event(starts_at=timezone.now() + timedelta(days=1))
        RSVP.objects.create(event=upcoming, user=self.guest)
        self.assertFalse(upcoming.can_be_reviewed_by(self.guest))

    # Basis path 2
    def test_not_without_rsvp(self):
        self.assertFalse(self.event.can_be_reviewed_by(self.stranger))

    # Basis path 3
    def test_not_if_already_reviewed(self):
        Review.objects.create(event=self.event, reviewer=self.guest, rating=4)
        self.assertFalse(self.event.can_be_reviewed_by(self.guest))

    # Basis path 4
    def test_guest_can_review(self):
        self.assertTrue(self.event.can_be_reviewed_by(self.guest))


class ReviewEventViewBasisPathTests(ReviewTestCase):
    """Basis path tests for ReviewEventView (SRS 3.1.29 Submit Event Review)."""

    # Basis path 1
    def test_stranger_cannot_review(self):
        self.client.force_login(self.stranger)
        response = self.client.post(self.review_url, {"rating": 5})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Review.objects.exists())

    # Basis path 2
    def test_invalid_review_is_not_saved(self):
        self.client.force_login(self.guest)
        response = self.client.post(self.review_url, {"comment": "No rating"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Review.objects.exists())

    # Basis path 3
    def test_valid_review_is_saved(self):
        self.client.force_login(self.guest)
        response = self.client.post(self.review_url, {"rating": 4})
        self.assertRedirects(response, self.event_url)
        self.assertTrue(Review.objects.filter(reviewer=self.guest, rating=4).exists())
