"""Basis path tests for SRS 3.1.18 Reply to a Comment and 3.1.19 React to a Comment."""

from django.test import TestCase

from skill_matchmaker.models import Post, Reaction, User


class ReplyToCommentBasisPathTests(TestCase):
    """Post.add_reply parent selection has one decision: V(G) = 2."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="thread-owner@ilstu.edu")
        cls.reader = User.objects.create_user(email="thread-reader@ilstu.edu")
        cls.post = Post.objects.create(author=cls.owner, title="Guitar", content="Practice")
        cls.root = cls.post.add_comment(cls.owner, "Which chords?")

    def test_reply_to_top_level_comment_saves_under_that_comment(self):
        """Path R1: the target has no parent, so it becomes the reply's parent."""
        saved = self.post.add_reply(self.root, self.reader, "Try C and G")
        saved.refresh_from_db()

        self.assertEqual(saved.parent, self.root)
        self.assertEqual(saved.post, self.post)
        self.assertEqual(saved.author, self.reader)
        self.assertEqual(saved.content, "Try C and G")

    def test_reply_to_existing_reply_saves_under_the_original_comment(self):
        """Path R2: the target already has a parent, so reuse that parent."""
        target = self.post.add_reply(self.root, self.owner, "Try C and G")
        saved = self.post.add_reply(target, self.reader, "I'll practice those")
        saved.refresh_from_db()

        self.assertEqual(saved.parent, self.root)
        self.assertFalse(target.replies.exists())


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
