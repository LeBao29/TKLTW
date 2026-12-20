
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone

from .retention import CLEANUP_KEY, MessageCleanupMiddleware, purge_expired_messages

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, Client
from django.urls import reverse

from apps.accounts.models import UserStatus
from apps.applications.models import Application, ApplicationStatus
from apps.applications.test_helpers import create_shared_test_data
from apps.notifications.models import Notification, NotificationType

from .models import Message
from .services import (
    send_message,
    get_conversation,
    get_unread_message_count,
    mark_conversation_as_read,
)


class MessagingWorkflowTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()

        cls.application = cls.data["application1"]

        cls.student = cls.data["student1"].user
        from apps.accounts.models import User
        from apps.companies.models import CompanyStaffGrant
        cls.employer = User.objects.create_user(email="chat-intake@example.org", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.data["company1"], user=cls.employer, role="INTAKE", active=True)

        cls.other_student = cls.data["student2"].user
        cls.other_employer = cls.data["company2"].user
        cls.admin = cls.data["admin"]

    def send(self, actor=None, body="Hello"):
        return send_message(
            actor=actor or self.student,
            application_id=self.application.pk,
            body=body,
        )

    def conversation_url(self):
        return reverse(
            "messaging:conversation",
            kwargs={"application_id": self.application.pk},
        )

    def read_url(self):
        return reverse(
            "messaging:mark-read",
            kwargs={"application_id": self.application.pk},
        )

    # ========================================
    # SERVICE TESTS
    # ========================================

    def test_01_student_sends_message(self):
        message = self.send()

        self.assertEqual(message.sender, self.student)
        self.assertEqual(message.recipient, self.employer)
        self.assertEqual(message.application, self.application)
        self.assertIsNone(message.read_at)

    def test_02_employer_replies(self):
        message = self.send(
            actor=self.employer,
            body="Thank you",
        )

        self.assertEqual(message.sender, self.employer)
        self.assertEqual(message.recipient, self.student)

    def test_03_notification_created(self):
        self.send()

        notification = Notification.objects.get(
            recipient=self.employer,
            type=NotificationType.MESSAGE,
        )

        self.assertEqual(
            notification.target_url,
            self.conversation_url(),
        )

    def test_04_empty_message_rejected(self):
        with self.assertRaises(ValidationError):
            self.send(body="")

        self.assertEqual(Message.objects.count(), 0)

    def test_05_whitespace_message_rejected(self):
        with self.assertRaises(ValidationError):
            self.send(body="   ")

    def test_06_long_message_rejected(self):
        with self.assertRaises(ValidationError):
            self.send(body="a" * 3001)

    def test_07_message_is_trimmed(self):
        message = self.send(body="  Hello  ")

        self.assertEqual(message.body, "Hello")

    def test_08_other_student_denied(self):
        with self.assertRaises(Application.DoesNotExist):
            self.send(actor=self.other_student)

    def test_09_other_employer_denied(self):
        with self.assertRaises(Application.DoesNotExist):
            self.send(actor=self.other_employer)

    def test_10_admin_denied(self):
        with self.assertRaises(PermissionDenied):
            self.send(actor=self.admin)

    def test_11_locked_sender_denied(self):
        self.student.status = UserStatus.LOCKED
        self.student.save(update_fields=["status"])

        with self.assertRaises(PermissionDenied):
            self.send()

    def test_12_locked_recipient_denied(self):
        self.employer.status = UserStatus.LOCKED
        self.employer.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.send()

    def test_13_closed_application_denied(self):
        statuses = [
            ApplicationStatus.REJECTED,
            ApplicationStatus.WITHDRAWN,
            ApplicationStatus.CANCELLED,
            ApplicationStatus.COMPLETED,
        ]

        for status in statuses:
            with self.subTest(status=status):
                self.application.status = status
                self.application.save(update_fields=["status"])

                with self.assertRaises(ValidationError):
                    self.send()

        self.assertEqual(Message.objects.count(), 0)

    def test_14_in_progress_can_send(self):
        self.application.status = ApplicationStatus.IN_PROGRESS
        self.application.save(update_fields=["status"])

        message = self.send()

        self.assertIsNotNone(message.pk)

    def test_15_participants_can_view_conversation(self):
        self.send()
        self.send(actor=self.employer)

        for user in [self.student, self.employer]:
            with self.subTest(user=user.email):
                result = get_conversation(
                    user=user,
                    application_id=self.application.pk,
                )

                self.assertEqual(result.count(), 2)

    def test_16_outsider_cannot_view_conversation(self):
        self.send()

        with self.assertRaises(Application.DoesNotExist):
            get_conversation(
                user=self.other_student,
                application_id=self.application.pk,
            )

    def test_17_unread_count_is_recipient_specific(self):
        self.send()
        self.send()
        self.send(actor=self.employer)

        self.assertEqual(
            get_unread_message_count(
                user=self.employer,
                application_id=self.application.pk,
            ),
            2,
        )

        self.assertEqual(
            get_unread_message_count(
                user=self.student,
                application_id=self.application.pk,
            ),
            1,
        )

    def test_18_mark_only_received_messages(self):
        outgoing = self.send()
        incoming = self.send(actor=self.employer)

        count = mark_conversation_as_read(
            user=self.student,
            application_id=self.application.pk,
        )

        outgoing.refresh_from_db()
        incoming.refresh_from_db()

        self.assertEqual(count, 1)
        self.assertIsNone(outgoing.read_at)
        self.assertIsNotNone(incoming.read_at)

    def test_19_mark_read_is_idempotent(self):
        message = self.send()

        first = mark_conversation_as_read(
            user=self.employer,
            application_id=self.application.pk,
        )

        message.refresh_from_db()
        first_read_at = message.read_at

        second = mark_conversation_as_read(
            user=self.employer,
            application_id=self.application.pk,
        )

        message.refresh_from_db()

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        self.assertEqual(message.read_at, first_read_at)

    def test_20_notification_failure_rolls_back_message(self):
        with patch(
            "apps.messaging.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.send()

        self.assertEqual(Message.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    # ========================================
    # VIEW TESTS
    # ========================================

    def test_21_anonymous_user_redirected(self):
        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 302)

    def test_22_student_conversation_page(self):
        self.client.force_login(self.student)

        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "messaging/conversation.html",
        )

    def test_23_employer_conversation_page(self):
        self.client.force_login(self.employer)

        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 200)

    def test_24_other_student_gets_404(self):
        self.client.force_login(self.other_student)

        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 404)

    def test_25_other_employer_gets_404(self):
        self.client.force_login(self.other_employer)

        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 404)

    def test_26_student_post_message(self):
        self.client.force_login(self.student)

        response = self.client.post(
            self.conversation_url(),
            {"body": "Student message"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Message.objects.count(), 1)

    def test_27_employer_post_reply(self):
        self.client.force_login(self.employer)

        response = self.client.post(
            self.conversation_url(),
            {"body": "Employer reply"},
        )

        self.assertEqual(response.status_code, 302)

        message = Message.objects.get()
        self.assertEqual(message.recipient, self.student)

    def test_28_invalid_form_does_not_save(self):
        self.client.force_login(self.student)

        response = self.client.post(
            self.conversation_url(),
            {"body": "   "},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Message.objects.count(), 0)

    def test_29_outsider_cannot_post(self):
        self.client.force_login(self.other_student)

        response = self.client.post(
            self.conversation_url(),
            {"body": "Unauthorized message"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Message.objects.count(), 0)

    def test_30_mark_read_requires_post(self):
        self.client.force_login(self.employer)

        response = self.client.get(self.read_url())

        self.assertEqual(response.status_code, 405)

    def test_31_recipient_can_mark_read(self):
        message = self.send()

        self.client.force_login(self.employer)

        response = self.client.post(self.read_url())

        self.assertEqual(response.status_code, 302)

        message.refresh_from_db()
        self.assertIsNotNone(message.read_at)

    def test_32_outsider_cannot_mark_read(self):
        message = self.send()

        self.client.force_login(self.other_employer)

        response = self.client.post(self.read_url())

        self.assertEqual(response.status_code, 404)

        message.refresh_from_db()
        self.assertIsNone(message.read_at)

    def test_33_get_does_not_mark_read(self):
        message = self.send()

        self.client.force_login(self.employer)

        self.client.get(self.conversation_url())

        message.refresh_from_db()
        self.assertIsNone(message.read_at)

    def test_34_post_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.student)

        response = csrf_client.post(
            self.conversation_url(),
            {"body": "Message without CSRF token"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Message.objects.count(), 0)

    def test_35_message_html_is_escaped(self):
        self.send(body="<script>alert(1)</script>")

        self.client.force_login(self.employer)

        response = self.client.get(self.conversation_url())

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(
            response,
            "<script>alert(1)</script>",
        )

        self.assertContains(
            response,
            "&lt;script&gt;alert(1)&lt;/script&gt;",
        )

    def test_36_recipient_cannot_be_overridden(self):
        self.client.force_login(self.student)

        response = self.client.post(
            self.conversation_url(),
            {
                "body": "Hello",
                "recipient": self.other_employer.pk,
                "sender": self.admin.pk,
            },
        )

        self.assertEqual(response.status_code, 302)

        message = Message.objects.get()

        self.assertEqual(message.sender, self.student)
        self.assertEqual(message.recipient, self.employer)

    def test_live_updates_for_both_participants_and_read_receipts(self):
        url = reverse("messaging:updates", args=[self.application.pk])
        self.client.force_login(self.student)
        params = {"user": self.student.pk}
        params["version"] = self.client.get(url, params).json()["version"]
        self.assertEqual(self.client.get(url, params).status_code, 204)
        message = self.send(body="<b>Hello</b>")
        sent = self.client.get(url, params).json()
        self.assertIn("Chưa đọc", sent["html"])
        self.assertIn("&lt;b&gt;Hello&lt;/b&gt;", sent["html"])
        self.assertEqual(sent["unread"], 0)
        params["version"] = sent["version"]
        self.client.force_login(self.employer)
        received = self.client.get(url, {"user": self.employer.pk})
        self.assertIn("no-store", received["Cache-Control"])
        self.assertEqual(received.json()["unread"], 1)
        message.refresh_from_db()
        self.assertIsNone(message.read_at)
        result = self.client.post(self.read_url(), HTTP_X_CHAT_REQUEST="read")
        self.assertEqual(result.status_code, 204)
        self.client.force_login(self.student)
        self.assertIn("Đã đọc", self.client.get(url, params).json()["html"])

    def test_updates_require_same_session_user_and_application_access(self):
        url = reverse("messaging:updates", args=[self.application.pk])
        self.client.force_login(self.other_student)
        self.assertEqual(self.client.get(url, {"user": self.other_student.pk}).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(url, {"user": self.employer.pk}).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_retention_boundary_uses_sent_time_and_preserves_application(self):
        now = timezone.now()
        cutoff = now - timedelta(days=7)
        old = self.send(body="expired")
        edge = self.send(actor=self.employer, body="at cutoff")
        fresh = self.send(body="recent")
        Message.objects.filter(pk=old.pk).update(created_at=cutoff - timedelta(days=1), read_at=now)
        Message.objects.filter(pk=edge.pk).update(created_at=cutoff)
        Message.objects.filter(pk=fresh.pk).update(created_at=cutoff + timedelta(seconds=1))
        with patch("apps.messaging.retention.timezone.now", return_value=now):
            self.assertEqual(purge_expired_messages(), 2)
            self.assertEqual(purge_expired_messages(), 0)
        self.assertEqual(list(Message.objects.values_list("pk", flat=True)), [fresh.pk])
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_expired_unread_disappears_from_page_and_live_updates_before_cleanup(self):
        self.client.force_login(self.employer)
        message = self.send(body="old message xyz")
        url = reverse("messaging:updates", args=[self.application.pk])
        params = {"user": self.employer.pk}
        params["version"] = self.client.get(url, params).json()["version"]
        Message.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(days=8))
        self.assertNotContains(self.client.get(self.conversation_url()), "old message xyz")
        data = self.client.get(url, params).json()
        self.assertEqual(data["unread"], 0)
        self.assertNotIn("old message xyz", data["html"])
        self.assertEqual(mark_conversation_as_read(user=self.employer, application_id=self.application.pk), 0)

    def test_cleanup_is_throttled_and_runs_on_traffic(self):
        cache.delete(CLEANUP_KEY)
        self.addCleanup(cache.delete, CLEANUP_KEY)
        message = self.send()
        Message.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(days=8))
        middleware = MessageCleanupMiddleware(lambda request: HttpResponse())
        with patch("apps.messaging.retention.purge_expired_messages", wraps=purge_expired_messages) as cleanup:
            middleware(None)
            middleware(None)
            cleanup.assert_called_once_with()
        self.assertFalse(Message.objects.filter(pk=message.pk).exists())
