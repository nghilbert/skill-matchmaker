"""Basis path tests for SRS 3.1.16 Comment on a Post."""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Comment, Post, User


class CommentOnPostTests(TestCase):
    """Top-level submission checks login, post existence and form validity: V(G) = 4."""

    @classmethod
    def setUpTestData(cls):
        author = User.objects.create_user("author@example.com")
        cls.commenter = User.objects.create_user("commenter@example.com")
        cls.post = Post.objects.create(author=author, title="Guitar lessons", content="Chords")
        cls.url = cls.post.get_absolute_url()

    def test_logged_out_user_cannot_comment(self):
        """Path 1: an anonymous submission redirects to login without saving."""
        response = self.client.post(self.url, {"content": "Nice post!"})

        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertFalse(Comment.objects.exists())

    def test_cannot_comment_on_missing_post(self):
        """Path 2: the member submits to a missing post and gets a 404."""
        self.client.force_login(self.commenter)

        response = self.client.post(
            reverse("post_detail", args=[self.post.pk + 1]),
            {"content": "Nice post!"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Comment.objects.exists())

    def test_blank_comment_shows_post_page_with_error(self):
        """Path 3: blank content redisplays the form and saves nothing."""
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"content": ""})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["post"], self.post)
        self.assertContains(response, "Enter a comment")
        self.assertFalse(Comment.objects.exists())

    def test_user_can_comment_and_is_sent_back_to_post_page(self):
        """Path 4: valid content saves one top-level comment and redirects to the post."""
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"content": "Nice post!"})

        self.assertRedirects(response, self.url)
        comment = Comment.objects.get()
        self.assertEqual(comment.content, "Nice post!")
        self.assertEqual(comment.post, self.post)
        self.assertEqual(comment.author, self.commenter)
        self.assertIsNone(comment.parent_id)
        self.assertContains(self.client.get(self.url), "Nice post!")
