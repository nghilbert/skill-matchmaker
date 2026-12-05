"""Basis path tests for SRS 3.1.13 Create a Post.

Test created by Patrick
"""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, User


class CreatePostTests(TestCase):
    """Basis path tests for submitting PostCreateView.

    The view is in skill_matchmaker/views/posts.py. Submitting it makes two decisions:
    LoginRequiredMixin checks that the user is logged in, then CreateView checks that the
    form is valid. V(G) = 3.
    """

    def setUp(self):
        self.author = User.objects.create_user(email="author@example.com", password="test-pass")
        self.member = User.objects.create_user(email="member@example.com", password="test-pass")
        self.create_url = reverse("create_post")

    def submit(self, title, content):
        return self.client.post(self.create_url, {"title": title, "content": content})

    def test_logged_out_user_is_sent_to_login(self):
        """Basis path 1: the user isn't logged in, so the post isn't saved."""
        response = self.submit("Guitar lessons", "I can teach chords.")

        self.assertRedirects(response, f"{reverse('login')}?next={self.create_url}")
        self.assertFalse(Post.objects.exists())

    def test_invalid_post_is_not_saved(self):
        """Basis path 2: the form isn't valid, so the page shows again with errors."""
        self.client.force_login(self.author)

        response = self.submit("Guitar lessons", "")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["content"])
        self.assertFalse(Post.objects.exists())

    def test_valid_post_is_saved_and_shown_to_other_members(self):
        """Basis path 3: the form is valid, so the post is saved and shown in the feed."""
        self.client.force_login(self.author)

        response = self.submit("Guitar lessons", "I can teach chords.")

        self.assertRedirects(response, reverse("home"))
        post = Post.objects.get()
        self.assertEqual(post.author, self.author)
        self.assertEqual(post.title, "Guitar lessons")
        self.assertEqual(post.content, "I can teach chords.")

        self.client.force_login(self.member)
        feed = self.client.get(reverse("home"))
        self.assertIn(post, feed.context["posts"])
        self.assertContains(feed, "Guitar lessons")
        self.assertContains(feed, "I can teach chords.")
