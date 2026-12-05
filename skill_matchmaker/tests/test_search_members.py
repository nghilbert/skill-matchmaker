"""Basis path tests for SRS 3.1.9 Search Members by Name.

Test created by Nathan Hilbert
"""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, User


class SearchByNameTests(TestCase):
    """Basis path tests for UserManager.search_by_name.

    The method is in skill_matchmaker/models/user.py. V(G) = 3, but the third path, which
    skips the loop, can't run: text that isn't blank always has a word to loop over.
    """

    def setUp(self):
        self.robert = User.objects.create_user(
            email="ryoung@ilstu.edu", first_name="Robert", last_name="Young"
        )
        User.objects.create_user(email="kyoung@ilstu.edu", first_name="Karen", last_name="Young")
        User.objects.create_user(
            email="ryoung2@ilstu.edu", first_name="Robert", last_name="Young", is_active=False
        )

    def assertMatches(self, text, expected):
        self.assertCountEqual(User.objects.search_by_name(text), expected)

    def test_blank_text_matches_nobody(self):
        """Basis path 1: blank text returns before the loop."""
        self.assertMatches("   ", [])

    def test_words_match_active_users_by_first_or_last_name(self):
        """Basis path 2: the loop keeps users whose name contains each word."""
        self.assertMatches("young rOB", [self.robert])


class SearchViewTests(TestCase):
    """Basis path tests for SearchView._first_tab_with_results (SRS 3.1.9 and 3.1.10).

    The method is in skill_matchmaker/views/search.py. V(G) = 4, but the fourth path, which
    skips the loop, can't run: _TABS always has two tabs to loop over.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            email="ehughes@ilstu.edu", first_name="Emily", last_name="Hughes"
        )
        User.objects.create_user(
            email="sjohnson@ilstu.edu", first_name="Steven", last_name="Johnson"
        )
        Post.objects.create(author=self.user, title="Intro to Python", content="Basics")
        self.client.force_login(self.user)

    def assertOpens(self, text, url_name):
        response = self.client.get(reverse("search"), {"q": text})
        self.assertRedirects(response, f"{reverse(url_name)}?q={text}")

    def test_member_results_open_members(self):
        """Basis path 1: the members tab has results, so it opens."""
        self.assertOpens("steven", "search_members")

    def test_only_post_results_open_posts(self):
        """Basis path 2: only the posts tab has results, so it opens."""
        self.assertOpens("intro", "search_posts")

    def test_no_results_open_members(self):
        """Basis path 3: no tab has results, so the first tab opens."""
        self.assertOpens("zzz", "search_members")
