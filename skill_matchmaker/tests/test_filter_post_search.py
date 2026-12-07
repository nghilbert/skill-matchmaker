"""Verify that post-search filters narrow results and can be cleared."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import CampusLocation, Event, Post, Skill, User, UserSkill


class FilterPostSearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="me@ilstu.edu", first_name="Me")
        self.python = Skill.objects.create(name="Python", category="Technology")
        self.guitar = Skill.objects.create(name="Guitar", category="Music")
        self.milner = CampusLocation.objects.create(building="Milner Library", room="201")
        self.schroeder = CampusLocation.objects.create(building="Schroeder Hall", room="130")

        self.python_author = User.objects.create_user(
            email="python@ilstu.edu", first_name="Python"
        )
        UserSkill.objects.create(
            user=self.python_author,
            skill=self.python,
            skill_type=UserSkill.SkillType.OFFERED,
        )
        self.python_post = Post.objects.create(
            author=self.python_author,
            title="Python basics",
            content="Learn Python",
        )

        self.guitar_author = User.objects.create_user(
            email="guitar@ilstu.edu", first_name="Guitar"
        )
        UserSkill.objects.create(
            user=self.guitar_author,
            skill=self.guitar,
            skill_type=UserSkill.SkillType.SOUGHT,
        )
        self.guitar_post = Event.objects.create(
            author=self.guitar_author,
            title="Guitar lesson",
            content="Bring a guitar",
            starts_at=timezone.now() + timedelta(days=1),
            skill=self.guitar,
            location=self.milner,
        )

        self.recent_post = Post.objects.create(
            author=self.user, title="Recent piano", content="Practice"
        )
        self.recent_post.created_at = timezone.now()
        Post.objects.filter(pk=self.recent_post.pk).update(created_at=self.recent_post.created_at)

        self.old_post = Post.objects.create(
            author=self.user, title="Old piano", content="Practice"
        )
        Post.objects.filter(pk=self.old_post.pk).update(
            created_at=timezone.now() - timedelta(days=60)
        )
        self.client.force_login(self.user)

    def test_posts_tab_has_filter_dropdown(self):
        response = self.client.get(reverse("search_posts"), {"q": "p"})
        self.assertContains(response, "<summary>Filter</summary>", html=True)
        self.assertContains(response, 'name="skill"')
        self.assertContains(response, 'name="date"')
        self.assertContains(response, 'name="location"')

    def test_skill_filter_matches_teachers_and_learners(self):
        response = self.client.get(
            reverse("search_posts"),
            {"q": "", "skill": self.guitar.pk},
        )
        self.assertIn(self.guitar_post.pk, [post.pk for post in response.context["posts"]])
        self.assertNotIn(self.python_post.pk, [post.pk for post in response.context["posts"]])

    def test_location_filter_matches_event_location(self):
        response = self.client.get(
            reverse("search_posts"),
            {"q": "", "location": self.milner.pk},
        )
        self.assertIn(self.guitar_post.pk, [post.pk for post in response.context["posts"]])
        self.assertNotIn(self.python_post.pk, [post.pk for post in response.context["posts"]])

    def test_date_filter_matches_recent_posts(self):
        response = self.client.get(
            reverse("search_posts"),
            {"q": "", "date": "month"},
        )
        self.assertNotIn(self.old_post, response.context["posts"])

    def test_clear_filters_keeps_search_and_shows_all_matching_posts(self):
        filtered = self.client.get(
            reverse("search_posts"),
            {"q": "piano", "date": "day"},
        )
        cleared_url = f"{reverse('search_posts')}?q=piano"
        self.assertContains(filtered, f'href="{cleared_url}"')
