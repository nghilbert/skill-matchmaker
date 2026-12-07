"""Verify that member-search filters use skills and minimum average ratings."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import Event, Review, Skill, User, UserSkill


class FilterMemberSearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="me@ilstu.edu", first_name="Current")
        self.python = Skill.objects.create(name="Python", category="Technology")
        self.teacher = self.make_member("teacher")
        self.learner = self.make_member("learner")
        self.unskilled = self.make_member("unskilled")
        self.high_rating = self.make_member("high")
        self.low_rating = self.make_member("low")
        self.unrated = self.make_member("unrated")

        UserSkill.objects.create(
            user=self.teacher,
            skill=self.python,
            skill_type=UserSkill.SkillType.OFFERED,
        )
        UserSkill.objects.create(
            user=self.learner,
            skill=self.python,
            skill_type=UserSkill.SkillType.SOUGHT,
        )
        UserSkill.objects.create(
            user=self.high_rating,
            skill=self.python,
            skill_type=UserSkill.SkillType.OFFERED,
        )
        UserSkill.objects.create(
            user=self.low_rating,
            skill=self.python,
            skill_type=UserSkill.SkillType.OFFERED,
        )
        self.add_reviews(self.high_rating, [5, 3])
        self.add_reviews(self.low_rating, [4, 3])
        self.client.force_login(self.user)
        self.url = reverse("search_members")

    def make_member(self, label):
        return User.objects.create_user(
            email=f"{label}@ilstu.edu",
            first_name="Member",
            last_name=label.title(),
        )

    def add_reviews(self, host, ratings):
        event = Event()
        event.author = host
        event.title = f"{host.last_name}'s event"
        event.content = "Learn a skill"
        event.starts_at = timezone.now() - timedelta(days=1)
        event.skill = self.python
        event.meeting_link = "https://example.com/meeting"
        event.save()
        for index, rating in enumerate(ratings):
            reviewer = User.objects.create_user(
                email=f"reviewer-{host.pk}-{index}@ilstu.edu",
            )
            Review.objects.create(event=event, reviewer=reviewer, rating=rating)

    def test_members_filter_matches_teachers_and_learners(self):
        response = self.client.get(self.url, {"skill": self.python.pk})

        self.assertCountEqual(
            response.context["members"],
            [self.teacher, self.learner, self.high_rating, self.low_rating],
        )
        self.assertNotIn(self.unskilled, response.context["members"])

    def test_reputation_filter_uses_average_host_rating_and_minimum(self):
        response = self.client.get(self.url, {"q": "member", "reputation": "4"})

        self.assertCountEqual(response.context["members"], [self.high_rating])

    def test_filter_selections_persist_and_clearing_restores_all_matches(self):
        response = self.client.get(
            self.url,
            {"q": "member", "skill": self.python.pk, "reputation": "4"},
        )

        self.assertContains(response, f'<option value="{self.python.pk}" selected>', html=False)
        self.assertContains(response, '<option value="4" selected>', html=False)
        self.assertCountEqual(response.context["members"], [self.high_rating])
        clear_url = f'{self.url}?q=member'
        self.assertContains(response, f'href="{clear_url}"')

        cleared = self.client.get(self.url, {"q": "member"})
        self.assertCountEqual(
            cleared.context["members"],
            [
                self.teacher,
                self.learner,
                self.unskilled,
                self.high_rating,
                self.low_rating,
                self.unrated,
            ],
        )

    def test_filter_dropdown_is_available_and_invalid_reputation_is_ignored(self):
        response = self.client.get(self.url, {"q": "member", "reputation": "6"})

        self.assertContains(response, "<summary>Filter</summary>", html=True)
        self.assertContains(response, 'name="skill"')
        self.assertContains(response, 'name="reputation"')
        self.assertEqual(response.context["filters"], {})
