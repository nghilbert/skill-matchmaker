from datetime import datetime, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import RSVP, CampusLocation, Event, Post, Skill, User


class EditEventTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="test-pass")
        self.other = User.objects.create_user(email="other@example.com", password="test-pass")
        self.skill = Skill.objects.create(name="Guitar", category="Music")
        self.other_skill = Skill.objects.create(name="Piano", category="Music")
        self.location = CampusLocation.objects.create(building="Milner Library", room="201")
        self.other_location = CampusLocation.objects.create(building="Schroeder Hall", room="130")
        self.starts_at = (timezone.now() + timedelta(days=7)).replace(second=0, microsecond=0)
        self.event = Event.objects.create(
            author=self.host,
            title="Guitar basics",
            content="Bring a guitar.",
            starts_at=self.starts_at,
            skill=self.skill,
            location=self.location,
        )
        self.url = reverse("edit_event", args=[self.event.pk])
        self.data = {
            "title": "Piano basics",
            "content": "Learn a new song.",
            "starts_at": timezone.localtime(self.starts_at + timedelta(days=1)).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "skill": self.other_skill.pk,
            "location": self.other_location.pk,
            "meeting_link": "https://example.com/piano",
        }
        self.client.force_login(self.host)

    def test_host_sees_event_edit_link_and_prefilled_form(self):
        response = self.client.get(self.event.get_absolute_url())
        self.assertContains(response, f'href="{self.url}">Edit</a>')
        self.assertNotContains(response, reverse("edit_post", args=[self.event.pk]))

        response = self.client.get(self.url)
        self.assertContains(response, "<h1>Edit event</h1>", html=True)
        self.assertContains(response, 'type="datetime-local"')
        self.assertContains(response, timezone.localtime(self.starts_at).strftime("%Y-%m-%dT%H:%M"))
        self.assertContains(response, f"Enter the time in {timezone.get_current_timezone_name()}.")
        self.assertContains(response, f'href="{self.event.get_absolute_url()}">Cancel</a>')
        form = response.context["form"]
        self.assertEqual(form.initial["title"], self.event.title)
        self.assertEqual(form.initial["skill"], self.skill.pk)
        self.assertEqual(form.initial["location"], self.location.pk)
        self.assertNotIn("author", form.fields)
        self.event.refresh_from_db()
        self.assertEqual(self.event.title, "Guitar basics")

    def test_saving_updates_post_and_event_fields_and_keeps_rsvps(self):
        rsvp = RSVP.objects.create(event=self.event, user=self.other)
        response = self.client.post(self.url, {**self.data, "author": self.other.pk})
        self.assertRedirects(response, self.event.get_absolute_url())

        self.event.refresh_from_db()
        post = Post.objects.get(pk=self.event.pk)
        self.assertEqual(post.title, self.data["title"])
        self.assertEqual(post.content, self.data["content"])
        self.assertEqual(self.event.starts_at, self.starts_at + timedelta(days=1))
        self.assertEqual(self.event.skill, self.other_skill)
        self.assertEqual(self.event.location, self.other_location)
        self.assertEqual(self.event.meeting_link, self.data["meeting_link"])
        self.assertEqual(self.event.author, self.host)
        self.assertTrue(RSVP.objects.filter(pk=rsvp.pk, event=self.event).exists())

        response = self.client.get(self.event.get_absolute_url())
        for value in ("Piano basics", "Learn a new song.", "Piano", "Schroeder Hall 130"):
            self.assertContains(response, value)
        self.assertContains(response, f'href="{self.data["meeting_link"]}"')
        self.assertContains(response, timezone.localtime(self.event.starts_at).isoformat())

    def test_can_switch_between_online_and_campus_meetings(self):
        response = self.client.post(self.url, {**self.data, "location": ""})
        self.assertRedirects(response, self.event.get_absolute_url())
        self.event.refresh_from_db()
        self.assertIsNone(self.event.location)
        self.assertEqual(self.event.meeting_link, self.data["meeting_link"])

        response = self.client.post(self.url, {**self.data, "meeting_link": ""})
        self.assertRedirects(response, self.event.get_absolute_url())
        self.event.refresh_from_db()
        self.assertEqual(self.event.location, self.other_location)
        self.assertEqual(self.event.meeting_link, "")

    def test_rejects_missing_location_and_link_without_saving_any_changes(self):
        response = self.client.post(self.url, {**self.data, "location": "", "meeting_link": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add a location or a meeting link.")
        self.assertEqual(response.context["form"]["title"].value(), "Piano basics")
        self.event.refresh_from_db()
        self.assertEqual(self.event.title, "Guitar basics")
        self.assertEqual(self.event.starts_at, self.starts_at)
        self.assertEqual(self.event.location, self.location)

    def test_invalid_fields_do_not_save_changes(self):
        for field, value in (
            ("title", ""),
            ("content", ""),
            ("starts_at", "not-a-date"),
            ("skill", 99999),
            ("location", 99999),
            ("meeting_link", "javascript:alert(1)"),
        ):
            with self.subTest(field=field):
                response = self.client.post(self.url, {**self.data, field: value})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.event.refresh_from_db()
                self.assertEqual(self.event.title, "Guitar basics")
                self.assertEqual(self.event.starts_at, self.starts_at)

    def test_non_host_cannot_see_link_or_edit_by_get_or_post(self):
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.event.get_absolute_url()), self.url)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        self.event.refresh_from_db()
        self.assertEqual(self.event.title, "Guitar basics")

    def test_logged_out_get_and_post_require_login(self):
        self.client.logout()
        for response in (self.client.get(self.url), self.client.post(self.url, self.data)):
            self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.event.refresh_from_db()
        self.assertEqual(self.event.title, "Guitar basics")

    def test_missing_event_and_ordinary_post_cannot_use_event_editor(self):
        post = Post.objects.create(author=self.host, title="Ordinary post", content="Hello")
        for pk in (post.pk, post.pk + 100):
            with self.subTest(pk=pk):
                url = reverse("edit_event", args=[pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, self.data).status_code, 404)
        response = self.client.get(post.get_absolute_url())
        self.assertContains(response, reverse("edit_post", args=[post.pk]))
        self.assertNotContains(response, "Event details")

    def test_start_time_uses_the_displayed_timezone(self):
        with timezone.override("America/Chicago"):
            response = self.client.get(self.url)
            self.assertContains(response, "Enter the time in America/Chicago.")
            local_start = timezone.localtime(self.starts_at)
            self.assertContains(response, local_start.strftime("%Y-%m-%dT%H:%M"))
            response = self.client.post(self.url, {**self.data, "starts_at": "2027-01-10T14:30"})
            self.assertRedirects(response, self.event.get_absolute_url())
            self.event.refresh_from_db()
            self.assertEqual(
                self.event.starts_at,
                timezone.make_aware(datetime(2027, 1, 10, 14, 30)),
            )
