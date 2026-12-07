"""Basis-path tests for the authenticated home page and logout navigation."""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, User


class LogoutNavigationBasisPathTests(TestCase):
    """The shared navigation has one authentication decision: V(G) = 2."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="member@example.com",
            password="test-password",
        )

    def test_path_1_logged_out_user_sees_login_and_signup_links(self):
        """Path 1: anonymous visitors see public account links, not logout controls."""
        response = self.client.get(reverse("login"))

        self.assertContains(response, f'href="{reverse("login")}"')
        self.assertContains(response, "Sign up")
        self.assertNotContains(response, f'action="{reverse("logout")}"')

    def test_path_2_logged_in_user_can_post_to_logout_and_end_the_session(self):
        """Path 2: authenticated navigation offers logout, which clears the session."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))

        self.assertContains(response, f'action="{reverse("logout")}"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)


class HomePageBasisPathTests(TestCase):
    """HomeView's post-enrichment loop has V(G) = 2: zero posts or one or more posts.

    LoginRequiredMixin adds the access-control path tested separately below.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            email="member@example.com",
            password="test-password",
        )

    def test_path_1_anonymous_user_is_redirected_to_login(self):
        """Path 1: a visitor without a session cannot open the home page."""
        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('home')}",
        )

    def test_path_2_authenticated_user_with_no_posts_sees_empty_state(self):
        """Path 2: the post loop is skipped and the page displays its empty state."""
        self.client.force_login(self.user)

        response = self.client.get(reverse("home"))

        self.assertContains(response, "No posts yet.")
        self.assertEqual(list(response.context["posts"]), [])

    def test_path_3_login_opens_home_and_enriches_each_post(self):
        """Path 3: after login, posts are shown with reaction and share context."""
        post = Post.objects.create(
            author=self.user,
            title="A new post",
            content="Post content",
        )

        response = self.client.post(
            reverse("login"),
            {"username": self.user.email, "password": "test-password"},
        )

        self.assertRedirects(response, reverse("home"))
        response = self.client.get(reverse("home"))
        displayed_post = response.context["posts"][0]

        self.assertEqual(displayed_post, post)
        self.assertTrue(displayed_post.reaction_list)
        self.assertEqual(
            displayed_post.share_url,
            f"http://testserver{post.get_absolute_url()}",
        )
        self.assertContains(response, "A new post")
