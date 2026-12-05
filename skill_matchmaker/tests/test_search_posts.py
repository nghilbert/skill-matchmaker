"""Basis path tests for SRS 3.1.10 Search User Posts by Name.

Test created by Nathan Hilbert
"""

from django.test import TestCase

from skill_matchmaker.models import Post


class SearchByTitleTests(TestCase):
    """Basis path tests for PostManager.search_by_title.

    The method is in skill_matchmaker/models/post.py. V(G) = 3, but the third path, which
    skips the loop, can't run: text that isn't blank always has a word to loop over.
    """

    def setUp(self):
        self.intro = Post.objects.create(title="Intro to Python", content="Basics")
        self.advanced = Post.objects.create(title="Advanced Python", content="Decorators")
        Post.objects.create(title="Watercolor painting", content="Brushes")

    def assertMatches(self, text, expected):
        self.assertCountEqual(Post.objects.search_by_title(text), expected)

    def test_blank_text_matches_no_posts(self):
        """Basis path 1: blank text returns before the loop."""
        self.assertMatches("   ", [])

    def test_words_match_anywhere_in_title(self):
        """Basis path 2: the loop keeps posts whose title contains each word."""
        self.assertMatches("pYTH intro", [self.intro])
