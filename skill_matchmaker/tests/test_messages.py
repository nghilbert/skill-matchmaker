from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Connection, Message, User


class MessageConnectionTests(TestCase):
    """Verify conversation ordering, message ownership, and accepted-connection access."""

    def setUp(self):
        self.alice = User.objects.create_user(email="alice@example.com", password="test-password")
        self.bob = User.objects.create_user(email="bob@example.com", password="test-password")
        self.carol = User.objects.create_user(email="carol@example.com", password="test-password")
        self.connection = Connection.objects.create(
            from_user=self.alice, to_user=self.bob, status=Connection.Status.ACCEPTED
        )
        self.client.force_login(self.alice)
        self.url = reverse("message_connection", args=[self.bob.pk])

    def test_connections_page_links_to_chat_for_each_accepted_connection(self):
        response = self.client.get(reverse("connections"))
        self.assertContains(
            response, f'<a class="button connection-message-button" href="{self.url}">Message</a>'
        )

    def test_chat_lists_messages_from_both_users_oldest_first(self):
        first = Message.objects.create(sender=self.alice, recipient=self.bob, content="First")
        second = Message.objects.create(sender=self.bob, recipient=self.alice, content="Second")

        response = self.client.get(self.url)

        self.assertEqual(list(response.context["messages"]), [first, second])
        self.assertContains(response, "First")
        self.assertContains(response, "Second")
        self.assertLess(response.content.index(b"First"), response.content.index(b"Second"))

    def test_post_creates_message_from_logged_in_user_and_redirects(self):
        response = self.client.post(
            self.url,
            {"content": "  Hello Bob  ", "sender": self.bob.pk, "recipient": self.carol.pk},
        )

        message = Message.objects.get()
        self.assertEqual(
            (message.sender, message.recipient, message.content),
            (self.alice, self.bob, "Hello Bob"),
        )
        self.assertRedirects(response, self.url)
        self.assertContains(self.client.get(self.url), "Hello Bob")

    def test_blank_or_whitespace_message_is_not_saved(self):
        for content in ("", "  \n\t  "):
            with self.subTest(content=content):
                response = self.client.post(self.url, {"content": content})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Enter a message")
                self.assertFalse(Message.objects.exists())

    def test_non_connection_cannot_read_or_send_messages(self):
        pending = Connection.objects.create(from_user=self.alice, to_user=self.carol)
        for url in (reverse("message_connection", args=[self.carol.pk]),):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {"content": "No"}).status_code, 404)
        self.assertFalse(Message.objects.exists())
        pending.delete()

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.url}",
            fetch_redirect_response=False,
        )

    def test_chat_rejects_nonexistent_and_self_recipient(self):
        for user_id in (self.alice.pk, 99999):
            with self.subTest(user_id=user_id):
                self.assertEqual(
                    self.client.get(reverse("message_connection", args=[user_id])).status_code,
                    404,
                )
