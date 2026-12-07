"""Basis path tests for SRS 3.1.18 Reply to a Comment and 3.1.19 React to a Comment.

Tests created by Zach Harvey. Each test names its path and checks its result.
"""

from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Comment, Post, Reaction, User


class ReplyToCommentBasisPathTests(TestCase):
    """Five basis paths through reply submission (SRS 3.1.18).

    Scope: LoginRequiredMixin, ReplyView/PostDetailView in views/posts.py and
    Post.add_reply in models/post.py. The four decisions are login, target lookup,
    form validity and whether the target has a parent: V(G) = 5 for this flow.
    The later post lookup cannot independently fail after a matching comment is found
    in a stable database. Rendering and model validation internals are outside this flow.
    """

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="thread-owner@ilstu.edu")
        cls.reader = User.objects.create_user(email="thread-reader@ilstu.edu")
        cls.post = Post.objects.create(author=cls.owner, title="Guitar", content="Practice")
        cls.root = cls.post.add_comment(cls.owner, "Which chords?")

    def setUp(self):
        self.url = reverse("reply_comment", args=[self.post.pk, self.root.pk])
        self.client.force_login(self.reader)

    def test_logged_out_user_is_sent_to_login(self):
        """Path R1: login fails, so no reply is saved."""
        self.client.logout()
        response = self.client.post(self.url, {"content": "Try C and G"})
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertEqual(Comment.objects.count(), 1)

    def test_missing_comment_returns_not_found(self):
        """Path R2: login succeeds but target lookup fails; nothing is saved."""
        url = reverse("reply_comment", args=[self.post.pk, self.root.pk + 1])
        response = self.client.post(url, {"content": "Try C and G"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.count(), 1)

    def test_blank_reply_is_not_saved(self):
        """Path R3: the target exists but the form is invalid; show the error."""
        response = self.client.post(self.url, {"content": "   "})
        self.assertContains(response, "Enter a reply")
        self.assertTrue(response.context["comments"][0].reply_form.errors["content"])
        self.assertEqual(Comment.objects.count(), 1)

    def test_reply_to_top_level_comment_saves_under_that_comment(self):
        """Path R4: valid form and a top-level target; save under that comment."""
        response = self.client.post(self.url, {"content": "Try C and G"})
        saved = Comment.objects.exclude(pk=self.root.pk).get()

        self.assertEqual(saved.parent, self.root)
        self.assertEqual(saved.post, self.post)
        self.assertEqual(saved.author, self.reader)
        self.assertEqual(saved.content, "Try C and G")
        self.assertRedirects(response, saved.get_absolute_url())
        page = self.client.get(response.url)
        self.assertContains(page, "Try C and G")
        self.assertTrue(page.context["comments"][0].thread_open)

    def test_reply_to_existing_reply_saves_under_the_original_comment(self):
        """Path R5: valid form and a reply target; reuse the original parent."""
        target = self.post.add_reply(self.root, self.owner, "Try C and G")
        url = reverse("reply_comment", args=[self.post.pk, target.pk])
        response = self.client.post(url, {"content": "I'll practice those"})
        saved = Comment.objects.exclude(pk__in=[self.root.pk, target.pk]).get()

        self.assertEqual(saved.parent, self.root)
        self.assertEqual(saved.post, self.post)
        self.assertEqual(saved.author, self.reader)
        self.assertEqual(saved.content, "I'll practice those")
        self.assertFalse(target.replies.exists())
        self.assertRedirects(response, saved.get_absolute_url())
        page = self.client.get(response.url)
        self.assertContains(page, "I&#x27;ll practice those")
        self.assertTrue(page.context["comments"][0].thread_open)


class CommentReactionActionBasisPathTests(TestCase):
    """Eight basis paths for comment reaction submission (SRS 3.1.19).

    Scope: LoginRequiredMixin, CommentReactView/ReactView.post in views/reactions.py
    and Reaction.toggle in models/reaction.py. Decisions: login, target lookup,
    valid emoji, new reaction, same emoji, next URL supplied and next URL safe.
    V(G) = 8 for this flow. The target-type decision in toggle is fixed to Comment;
    both comments and replies take that branch. ORM internals are outside this flow.
    """

    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user(email="reactor@ilstu.edu")
        cls.owner = User.objects.create_user(email="comment-owner@ilstu.edu")
        cls.post = Post.objects.create(author=cls.owner, title="Guitar", content="Practice")
        cls.comment = cls.post.add_comment(cls.owner, "Which chords?")
        cls.reply = cls.post.add_reply(cls.comment, cls.owner, "Try C and G")

    def setUp(self):
        self.client.force_login(self.viewer)
        self.url = reverse("react_comment", args=[self.comment.pk])

    def assertShown(self, target, counts, picked=None):
        """Check the reaction data rendered on the post page for this target."""
        page = self.client.get(self.post.get_absolute_url())
        root = page.context["comments"][0]
        shown = root if target.pk == root.pk else root.thread_replies[0]
        self.assertEqual(shown.pk, target.pk)
        self.assertEqual(
            {entry["value"]: entry["count"] for entry in shown.reaction_list},
            {emoji: counts.get(emoji, 0) for emoji in Reaction.Emoji.values},
        )
        self.assertEqual(
            [entry["value"] for entry in shown.reaction_list if entry["picked"]],
            [] if picked is None else [picked],
        )

    def test_logged_out_user_is_sent_to_login(self):
        """Path A1: login fails; no reaction is saved."""
        self.client.logout()
        response = self.client.post(self.url, {"emoji": Reaction.Emoji.HEART})
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertFalse(Reaction.objects.exists())

    def test_missing_comment_returns_not_found(self):
        """Path A2: target lookup fails; no reaction is saved."""
        url = reverse("react_comment", args=[self.reply.pk + 1])
        response = self.client.post(url, {"emoji": Reaction.Emoji.HEART})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Reaction.objects.exists())

    def test_invalid_emoji_is_rejected(self):
        """Path A3: emoji validation fails; no reaction is saved."""
        response = self.client.post(self.url, {"emoji": "banana"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Reaction.objects.exists())

    def test_new_reaction_is_saved_and_shown(self):
        """Path A4: create a reaction, with no next URL; return to its target.

        Exercise the same path for both a comment and a reply.
        """
        for target in (self.comment, self.reply):
            with self.subTest(target=target.pk):
                url = reverse("react_comment", args=[target.pk])
                response = self.client.post(url, {"emoji": Reaction.Emoji.HEART})
                self.assertRedirects(response, target.get_absolute_url())
                reaction = target.reactions.get()
                self.assertEqual(reaction.user, self.viewer)
                self.assertEqual(reaction.emoji, Reaction.Emoji.HEART)
                self.assertIsNone(reaction.post_id)
                self.assertShown(target, {Reaction.Emoji.HEART: 1}, Reaction.Emoji.HEART)

    def test_same_emoji_removes_my_reaction(self):
        """Path A5: an existing matching emoji is removed; no next URL."""
        for target in (self.comment, self.reply):
            with self.subTest(target=target.pk):
                Reaction.objects.create(
                    comment=target, user=self.viewer, emoji=Reaction.Emoji.HEART
                )
                other = Reaction.objects.create(
                    comment=target, user=self.owner, emoji=Reaction.Emoji.HEART
                )
                url = reverse("react_comment", args=[target.pk])
                response = self.client.post(url, {"emoji": Reaction.Emoji.HEART})
                self.assertRedirects(response, target.get_absolute_url())
                self.assertEqual(list(target.reactions.all()), [other])
                self.assertShown(target, {Reaction.Emoji.HEART: 1})

    def test_different_emoji_switches_my_reaction(self):
        """Path A6: an existing different emoji is updated; no next URL."""
        for target in (self.comment, self.reply):
            with self.subTest(target=target.pk):
                original = Reaction.objects.create(
                    comment=target, user=self.viewer, emoji=Reaction.Emoji.HEART
                )
                url = reverse("react_comment", args=[target.pk])
                response = self.client.post(url, {"emoji": Reaction.Emoji.LAUGH})
                self.assertRedirects(response, target.get_absolute_url())
                reaction = target.reactions.get()
                self.assertEqual(reaction.pk, original.pk)
                self.assertEqual(reaction.user, self.viewer)
                self.assertEqual(reaction.emoji, Reaction.Emoji.LAUGH)
                self.assertIsNone(reaction.post_id)
                self.assertShown(target, {Reaction.Emoji.LAUGH: 1}, Reaction.Emoji.LAUGH)

    def test_safe_next_url_is_followed(self):
        """Path A7: create a reaction and follow a supplied safe next URL."""
        response = self.client.post(
            self.url, {"emoji": Reaction.Emoji.THUMBS_UP, "next": reverse("home")}
        )
        self.assertRedirects(response, reverse("home"))
        reaction = self.comment.reactions.get()
        self.assertEqual(reaction.user, self.viewer)
        self.assertEqual(reaction.emoji, Reaction.Emoji.THUMBS_UP)
        self.assertShown(self.comment, {Reaction.Emoji.THUMBS_UP: 1}, Reaction.Emoji.THUMBS_UP)

    def test_unsafe_next_url_is_ignored(self):
        """Path A8: create a reaction but reject an off-site next URL."""
        url = reverse("react_comment", args=[self.reply.pk])
        response = self.client.post(
            url, {"emoji": Reaction.Emoji.THUMBS_DOWN, "next": "https://example.com/"}
        )
        self.assertRedirects(response, self.reply.get_absolute_url())
        reaction = self.reply.reactions.get()
        self.assertEqual(reaction.user, self.viewer)
        self.assertEqual(reaction.emoji, Reaction.Emoji.THUMBS_DOWN)
        self.assertShown(self.reply, {Reaction.Emoji.THUMBS_DOWN: 1}, Reaction.Emoji.THUMBS_DOWN)
        self.assertTrue(self.client.get(response.url).context["comments"][0].thread_open)


class CommentReactionBasisPathTests(TestCase):
    """Comment.reaction_summary tally loop has two decisions: V(G) = 3."""

    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_user(email="reaction-viewer@ilstu.edu")
        cls.other = User.objects.create_user(email="reaction-other@ilstu.edu")
        post = Post.objects.create(author=cls.other, title="Guitar", content="Practice")
        cls.comment = post.add_comment(cls.other, "Which chords?")
        cls.reply = post.add_reply(cls.comment, cls.viewer, "Try C and G")

    def assertSummary(self, target, counts, picked=None):
        summary = target.reaction_summary(self.viewer)
        self.assertEqual(
            {entry["value"]: entry["count"] for entry in summary},
            {emoji: counts.get(emoji, 0) for emoji in Reaction.Emoji.values},
        )
        self.assertEqual(
            [entry["value"] for entry in summary if entry["picked"]],
            [] if picked is None else [picked],
        )

    def test_no_reactions_returns_zero_counts_and_no_selection(self):
        """Path C1: skip the loop for a comment with no reactions."""
        Reaction.objects.create(comment=self.reply, user=self.viewer, emoji=Reaction.Emoji.HEART)

        self.assertSummary(self.comment, {})

    def test_another_members_reaction_counts_without_becoming_my_selection(self):
        """Path C2: count the reaction and take the false branch of the owner check."""
        emoji = Reaction.Emoji.THUMBS_UP
        Reaction.objects.create(comment=self.comment, user=self.other, emoji=emoji)

        self.assertSummary(self.comment, {emoji: 1})

    def test_my_reaction_on_a_reply_counts_and_is_selected(self):
        """Path C3: count the reaction and take the true branch of the owner check."""
        emoji = Reaction.Emoji.LAUGH
        Reaction.objects.create(comment=self.reply, user=self.viewer, emoji=emoji)

        self.assertSummary(self.reply, {emoji: 1}, picked=emoji)
