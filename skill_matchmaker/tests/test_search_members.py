"""Basis path tests for SRS 3.1.9 Search Members by Name.

Test created by Nathan Hilbert
"""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, User


class SearchByNameTests(TestCase):
    """Basis path tests for UserManager.search_by_name (SRS 3.1.9 Search Members by Name)."""

    def setUp(self):
        self.jane = User.objects.create_user(
            email="jane@ilstu.edu", first_name="Jane", last_name="Doe"
        )
        self.john = User.objects.create_user(
            email="john@ilstu.edu", first_name="John", last_name="Janeway"
        )
        User.objects.create_user(
            email="janet@ilstu.edu", first_name="Janet", last_name="Doe", is_active=False
        )

    def assertMatches(self, text, expected):
        self.assertCountEqual(User.objects.search_by_name(text), expected)

    # Basis path 1
    def test_blank_text_matches_nobody(self):
        self.assertMatches("   ", [])

    # Basis path 2
    def test_one_word_matches_first_or_last_name(self):
        self.assertMatches("jAN", [self.jane, self.john])

    # Basis path 3
    def test_every_word_must_match(self):
        self.assertMatches("doe jane", [self.jane])


class SearchViewTests(TestCase):
    """Basis path tests for SearchView, which opens the first search tab with results."""

    def setUp(self):
        self.user = User.objects.create_user(email="me@ilstu.edu", first_name="Sam")
        User.objects.create_user(email="ada@ilstu.edu", first_name="Ada", last_name="Lovelace")
        Post.objects.create(author=self.user, title="Intro to Python", content="Basics")
        self.client.force_login(self.user)

    def assertOpens(self, text, url_name):
        response = self.client.get(reverse("search"), {"q": text})
        self.assertRedirects(response, f"{reverse(url_name)}?q={text}")

    # Basis path 1
    def test_member_results_open_members(self):
        self.assertOpens("ada", "search_members")

    # Basis path 2
    def test_only_post_results_open_posts(self):
        self.assertOpens("intro", "search_posts")

    # Basis path 3
    def test_no_results_open_members(self):
        self.assertOpens("zzz", "search_members")
