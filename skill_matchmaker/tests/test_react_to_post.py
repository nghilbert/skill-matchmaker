"""Basis path tests for SRS 3.1.17 React to a Post.

Test created by Patrick
"""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, Reaction, User


class ReactToPostTests(TestCase):
    """Basis path tests for reacting to a post.

    Reacting runs ReactView.post in skill_matchmaker/views/reactions.py and Reaction.toggle in
    skill_matchmaker/models/reaction.py. Together they make seven decisions: is the user logged
    in, does the post exist, is the emoji valid, is this a new reaction, is it the same emoji as
    before, was a next URL sent, and is that next URL safe. V(G) = 8.
    """

    def setUp(self):
        self.author = User.objects.create_user(email="author@example.com", password="test-pass")
        self.member = User.objects.create_user(email="member@example.com", password="test-pass")
        self.post = Post.objects.create(
            author=self.author, title="Guitar lessons", content="I can teach chords."
        )
        self.react_url = reverse("react", args=[self.post.pk])
        self.post_url = self.post.get_absolute_url()

    def react(self, emoji, next_url=None):
        data = {"emoji": emoji}
        if next_url is not None:
            data["next"] = next_url
        return self.client.post(self.react_url, data)

    def shown_reactions(self):
        """Return the reactions shown on the post page, keyed by emoji."""
        response = self.client.get(self.post_url)
        return {r["value"]: r for r in response.context["reaction_list"]}

    def test_logged_out_user_is_sent_to_login(self):
        """Basis path 1: the user isn't logged in, so nothing is saved."""
        response = self.react(Reaction.Emoji.HEART)

        self.assertRedirects(response, f"{reverse('login')}?next={self.react_url}")
        self.assertFalse(Reaction.objects.exists())

    def test_missing_post_returns_not_found(self):
        """Basis path 2: the post doesn't exist, so the response is a 404."""
        self.client.force_login(self.member)

        response = self.client.post(
            reverse("react", args=[self.post.pk + 1]), {"emoji": Reaction.Emoji.HEART}
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Reaction.objects.exists())

    def test_invalid_emoji_is_rejected(self):
        """Basis path 3: the emoji isn't one of the 4 choices, so nothing is saved."""
        self.client.force_login(self.member)

        response = self.react("banana")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Reaction.objects.exists())

    def test_new_reaction_is_saved_and_shown_on_post(self):
        """Basis path 4 (baseline): there's no earlier reaction and no next URL, so the reaction
        is saved and the user goes back to the post, where their emoji is shown."""
        self.client.force_login(self.member)

        response = self.react(Reaction.Emoji.HEART)

        self.assertRedirects(response, self.post_url)
        reaction = Reaction.objects.get()
        self.assertEqual(reaction.post, self.post)
        self.assertEqual(reaction.user, self.member)
        self.assertEqual(reaction.emoji, Reaction.Emoji.HEART)

        shown = self.shown_reactions()
        self.assertTrue(shown[Reaction.Emoji.HEART]["picked"])
        self.assertEqual(shown[Reaction.Emoji.HEART]["count"], 1)

    def test_same_emoji_again_removes_reaction(self):
        """Basis path 5: the user picks the emoji they already had, so it's removed."""
        Reaction.objects.create(post=self.post, user=self.member, emoji=Reaction.Emoji.HEART)
        self.client.force_login(self.member)

        response = self.react(Reaction.Emoji.HEART)

        self.assertRedirects(response, self.post_url)
        self.assertFalse(Reaction.objects.exists())

        shown = self.shown_reactions()
        self.assertFalse(shown[Reaction.Emoji.HEART]["picked"])
        self.assertEqual(shown[Reaction.Emoji.HEART]["count"], 0)

    def test_different_emoji_switches_reaction(self):
        """Basis path 6: the user picks a different emoji, so the reaction switches to it."""
        Reaction.objects.create(post=self.post, user=self.member, emoji=Reaction.Emoji.HEART)
        self.client.force_login(self.member)

        response = self.react(Reaction.Emoji.LAUGH)

        self.assertRedirects(response, self.post_url)
        reaction = Reaction.objects.get()
        self.assertEqual(reaction.user, self.member)
        self.assertEqual(reaction.emoji, Reaction.Emoji.LAUGH)

        shown = self.shown_reactions()
        self.assertFalse(shown[Reaction.Emoji.HEART]["picked"])
        self.assertEqual(shown[Reaction.Emoji.HEART]["count"], 0)
        self.assertTrue(shown[Reaction.Emoji.LAUGH]["picked"])
        self.assertEqual(shown[Reaction.Emoji.LAUGH]["count"], 1)

    def test_safe_next_url_is_followed(self):
        """Basis path 7: a safe next URL is sent, so the user is redirected there. The author
        reacts to their own post here, which the SRS also allows."""
        self.client.force_login(self.author)

        response = self.react(Reaction.Emoji.THUMBS_UP, next_url=reverse("home"))

        self.assertRedirects(response, reverse("home"))
        reaction = Reaction.objects.get()
        self.assertEqual(reaction.user, self.author)
        self.assertEqual(reaction.emoji, Reaction.Emoji.THUMBS_UP)

    def test_unsafe_next_url_is_ignored(self):
        """Basis path 8: the next URL points to another site, so it's ignored and the user goes
        back to the post."""
        self.client.force_login(self.member)

        response = self.react(Reaction.Emoji.THUMBS_DOWN, next_url="https://evil.com")

        self.assertRedirects(response, self.post_url)
        self.assertEqual(Reaction.objects.get().emoji, Reaction.Emoji.THUMBS_DOWN)
