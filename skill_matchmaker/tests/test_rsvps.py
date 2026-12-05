from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import RSVP, CampusLocation, Event, Post, Skill, User


class RSVPTestCase(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="test-password")
        self.guest = User.objects.create_user(email="guest@example.com", password="test-password")
        self.event = Event.objects.create(
            author=self.host,
            title="Guitar basics",
            content="Bring a guitar if you have one.",
            starts_at=timezone.now() + timedelta(days=7),
            skill=Skill.objects.create(name="Guitar", category="Music"),
            location=CampusLocation.objects.create(building="Milner Library", room="201"),
        )
        self.rsvp_url = reverse("rsvp", args=[self.event.pk])
        self.event_url = self.event.get_absolute_url()

    def start_event(self):
        self.event.starts_at = timezone.now() - timedelta(minutes=1)
        self.event.save()


class RSVPModelTests(RSVPTestCase):
    def test_toggle_adds_then_cancels(self):
        RSVP.toggle(self.event, self.guest)
        self.assertEqual(list(self.event.rsvps.values_list("user", flat=True)), [self.guest.pk])

        RSVP.toggle(self.event, self.guest)
        self.assertFalse(self.event.rsvps.exists())

    def test_blocks_duplicate_rsvp(self):
        RSVP.objects.create(event=self.event, user=self.guest)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RSVP.objects.create(event=self.event, user=self.guest)

    def test_str(self):
        rsvp = RSVP.objects.create(event=self.event, user=self.guest)
        self.assertEqual(str(rsvp), "guest@example.com RSVP'd to Guitar basics")

    def test_has_started(self):
        self.assertFalse(self.event.has_started())
        self.start_event()
        self.assertTrue(self.event.has_started())


class RSVPViewTests(RSVPTestCase):
    def test_guest_rsvps_then_cancels(self):
        self.client.force_login(self.guest)

        response = self.client.post(self.rsvp_url)
        self.assertRedirects(response, self.event_url)
        self.assertTrue(self.event.rsvps.filter(user=self.guest).exists())

        self.client.post(self.rsvp_url)
        self.assertFalse(self.event.rsvps.exists())

    def test_host_cannot_rsvp(self):
        self.client.force_login(self.host)
        response = self.client.post(self.rsvp_url)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.event.rsvps.exists())

    def test_cannot_rsvp_after_event_starts(self):
        self.start_event()
        self.client.force_login(self.guest)
        response = self.client.post(self.rsvp_url)
        self.assertRedirects(response, self.event_url)
        self.assertFalse(self.event.rsvps.exists())

    def test_cannot_cancel_after_event_starts(self):
        RSVP.objects.create(event=self.event, user=self.guest)
        self.start_event()
        self.client.force_login(self.guest)
        self.client.post(self.rsvp_url)
        self.assertTrue(self.event.rsvps.filter(user=self.guest).exists())

    def test_requires_login(self):
        response = self.client.post(self.rsvp_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        self.assertFalse(self.event.rsvps.exists())

    def test_only_allows_post(self):
        self.client.force_login(self.guest)
        self.assertEqual(self.client.get(self.rsvp_url).status_code, 405)

    def test_plain_post_gives_404(self):
        post = Post.objects.create(author=self.host, title="Not an event", content="Content")
        self.client.force_login(self.guest)
        response = self.client.post(reverse("rsvp", args=[post.pk]))
        self.assertEqual(response.status_code, 404)


class EventPageTests(RSVPTestCase):
    def test_guest_sees_rsvp_button(self):
        self.client.force_login(self.guest)
        response = self.client.get(self.event_url)
        self.assertContains(response, f'action="{self.rsvp_url}"')
        self.assertContains(response, "No RSVPs yet.")

    def test_button_says_cancel_after_rsvp(self):
        RSVP.objects.create(event=self.event, user=self.guest)
        self.client.force_login(self.guest)
        self.assertContains(self.client.get(self.event_url), "Cancel RSVP")

    def test_host_sees_no_button(self):
        self.client.force_login(self.host)
        response = self.client.get(self.event_url)
        self.assertNotContains(response, f'action="{self.rsvp_url}"')
        self.assertContains(response, "RSVPs (0)")

    def test_shows_who_rsvped(self):
        self.guest.first_name = "Gina"
        self.guest.last_name = "Guest"
        self.guest.save()
        RSVP.objects.create(event=self.event, user=self.guest)
        self.client.force_login(self.host)
        response = self.client.get(self.event_url)
        self.assertContains(response, "RSVPs (1)")
        self.assertContains(response, "Gina Guest")

    def test_no_button_after_event_starts(self):
        self.start_event()
        self.client.force_login(self.guest)
        response = self.client.get(self.event_url)
        self.assertNotContains(response, f'action="{self.rsvp_url}"')
        self.assertContains(response, "RSVPs are closed")

    def test_plain_post_has_no_rsvp_section(self):
        post = Post.objects.create(author=self.host, title="Not an event", content="Content")
        self.client.force_login(self.guest)
        self.assertNotContains(self.client.get(post.get_absolute_url()), "RSVPs")


class RSVPToggleBasisPathTests(RSVPTestCase):
    """Basis path tests for RSVP.toggle (SRS 3.1.23 RSVP to an Event)."""

    def has_rsvp(self):
        return RSVP.objects.filter(event=self.event, user=self.guest).exists()

    # Basis path 1
    def test_toggle_creates_rsvp(self):
        RSVP.toggle(self.event, self.guest)
        self.assertTrue(self.has_rsvp())

    # Basis path 2
    def test_toggle_cancels_rsvp(self):
        RSVP.objects.create(event=self.event, user=self.guest)
        RSVP.toggle(self.event, self.guest)
        self.assertFalse(self.has_rsvp())


class RSVPViewBasisPathTests(RSVPTestCase):
    """Basis path tests for RSVPView (SRS 3.1.23 RSVP to an Event)."""

    def has_rsvp(self):
        return RSVP.objects.filter(event=self.event, user=self.guest).exists()

    # Basis path 1
    def test_host_cannot_rsvp(self):
        self.client.force_login(self.host)
        response = self.client.post(self.rsvp_url)
        self.assertEqual(response.status_code, 403)

    # Basis path 2
    def test_guest_rsvps_before_start(self):
        self.client.force_login(self.guest)
        response = self.client.post(self.rsvp_url)
        self.assertRedirects(response, self.event_url)
        self.assertTrue(self.has_rsvp())

    # Basis path 3
    def test_guest_cannot_rsvp_after_start(self):
        self.start_event()
        self.client.force_login(self.guest)
        response = self.client.post(self.rsvp_url)
        self.assertRedirects(response, self.event_url)
        self.assertFalse(self.has_rsvp())
