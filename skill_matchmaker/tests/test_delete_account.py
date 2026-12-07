from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from skill_matchmaker.models import Comment, Post, Reaction, Skill, User, UserSkill


class DeleteAccountTests(TestCase):
    """Verify password confirmation, cleanup, and retained user-authored content."""

    password = "CampusPractice847!"

    def setUp(self):
        self.user = User.objects.create_user(email="person@ilstu.edu", password=self.password)
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("delete_account"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('delete_account')}",
        )

    def test_confirmation_page_has_password_field_warning_and_cancel_link(self):
        response = self.client.get(reverse("delete_account"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="password"')
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, 'class="delete-warning"')
        self.assertContains(response, "Warning: This action cannot be undone")
        self.assertContains(response, "permanently delete your reactions and skills")
        self.assertContains(
            response,
            'Your posts and comments will stay, but show "Deleted user" as their author.',
        )
        self.assertContains(response, 'class="delete-actions"')
        self.assertContains(
            response,
            f'class="button" href="{reverse("account_settings")}">Cancel</a>',
        )
        self.assertContains(response, '<div class="delete-actions">')

    def test_incorrect_password_does_not_delete_or_log_out_user(self):
        response = self.client.post(reverse("delete_account"), {"password": "wrong"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Incorrect password.")
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_correct_password_deletes_account_skills_and_reactions(self):
        skill = Skill.objects.create(name="Guitar", category="Music")
        UserSkill.objects.create(user=self.user, skill=skill)
        post = Post.objects.create(author=self.user, title="Post", content="Content")
        Reaction.objects.create(user=self.user, post=post, emoji=Reaction.Emoji.HEART)

        response = self.client.post(reverse("delete_account"), {"password": self.password})

        self.assertRedirects(response, reverse("account_deleted"))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(UserSkill.objects.exists())
        self.assertFalse(Reaction.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)

        deleted_response = self.client.get(reverse("account_deleted"))
        self.assertContains(deleted_response, "Your account was deleted")

    def test_correct_password_keeps_posts_and_comments_without_author(self):
        post = Post.objects.create(author=self.user, title="Post", content="Content")
        comment = Comment.objects.create(author=self.user, post=post, content="Comment")

        self.client.post(reverse("delete_account"), {"password": self.password})

        post.refresh_from_db()
        comment.refresh_from_db()
        self.assertIsNone(post.author)
        self.assertIsNone(comment.author)
        self.assertEqual(str(comment), "Comment by Deleted user on Post")

    def test_post_page_shows_deleted_user_as_author(self):
        reader = User.objects.create_user(email="reader@ilstu.edu", password=self.password)
        post = Post.objects.create(author=self.user, title="Post", content="Content")
        Comment.objects.create(author=self.user, post=post, content="Comment")
        self.client.post(reverse("delete_account"), {"password": self.password})

        self.client.force_login(reader)
        response = self.client.get(post.get_absolute_url())

        self.assertContains(response, "Deleted user", count=2)
        self.assertNotContains(response, self.user.email)

    def test_user_can_delete_then_re_register_verify_and_log_in(self):
        self.client.post(reverse("delete_account"), {"password": self.password})

        registration = self.client.post(
            reverse("register"),
            {
                "email": self.user.email,
                "first_name": "Person",
                "last_name": "Example",
                "password1": self.password,
                "password2": self.password,
            },
        )

        self.assertRedirects(registration, reverse("check_email"))
        self.assertEqual(len(mail.outbox), 1)
        user = User.objects.get(email=self.user.email)
        self.assertFalse(user.is_active)

        activation_path = urlsplit(mail.outbox[0].body.splitlines()[-1]).path
        activation = self.client.get(activation_path)

        self.assertRedirects(activation, reverse("login"))
        login = self.client.post(
            reverse("login"),
            {"username": self.user.email, "password": self.password},
        )

        self.assertRedirects(login, reverse("home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_deleting_account_removes_profile_picture(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            self.user.profile_picture.save(
                "profile.png",
                SimpleUploadedFile("profile.png", b"profile image"),
            )
            picture_path = Path(media_root) / self.user.profile_picture.name
            self.assertTrue(picture_path.exists())

            self.client.post(reverse("delete_account"), {"password": self.password})

            self.assertFalse(picture_path.exists())
