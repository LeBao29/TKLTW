from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.applications.test_helpers import create_shared_test_data, create_test_application
from apps.mediafiles.models import StoredFile
from apps.notifications.models import Notification
from .models import Message
from .retention import purge_expired_messages
from .services import get_unread_message_count, mark_conversation_as_read, recall_message, send_message


class MessageMutationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()
        cls.ap = cls.data["application1"]
        cls.student = cls.data["student1"].user
        from apps.accounts.models import User
        from apps.companies.models import CompanyStaffGrant
        cls.employer = User.objects.create_user(email="chat-intake@example.org", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.data["company1"], user=cls.employer, role="INTAKE", active=True)
        cls.other_ap = create_test_application(cls.data["student1"], cls.data["opportunity2"])

    def send(self, actor=None, body="Nội dung ban đầu", attachment=None):
        return send_message(actor=actor or self.student, application_id=self.ap.pk,
                            body=body, attachment=attachment)

    def file(self):
        return SimpleUploadedFile("minhchung.pdf", b"%PDF-1.4\n%%EOF")

    def url(self, name, item, application=None):
        return reverse("messaging:" + name, args=[(application or self.ap).pk, item.pk])

    def mutate(self, name, item, body=None, application=None, ajax=True):
        return self.client.post(self.url(name, item, application), {} if body is None else {"body": body},
                                **({"HTTP_X_CHAT_REQUEST": "mutate"} if ajax else {}))

    def updates(self, user, version=""):
        return self.client.get(reverse("messaging:updates", args=[self.ap.pk]),
                               {"user": user.pk, "version": version})

    def test_edit_older_message_invalidates_poll_and_preserves_receipt(self):
        item = self.send()
        newer = self.send(body="Newer message")
        mark_conversation_as_read(user=self.employer, application_id=self.ap.pk)
        item.refresh_from_db()
        read_at, created = item.read_at, item.created_at
        self.client.force_login(self.employer)
        initial = self.updates(self.employer).json()
        self.client.force_login(self.student)
        notices = Notification.objects.count()
        self.assertEqual(self.mutate("edit", item, "<b>Nội dung mới</b>").status_code, 204)
        item.refresh_from_db()
        self.assertEqual(item.body, "<b>Nội dung mới</b>")
        self.assertIsNotNone(item.edited_at)
        self.assertEqual(item.read_at, read_at)
        self.assertEqual(item.created_at, created)
        self.assertEqual(Notification.objects.count(), notices)
        self.client.force_login(self.employer)
        updated = self.updates(self.employer, initial["version"]).json()
        self.assertIn("&lt;b&gt;Nội dung mới&lt;/b&gt;", updated["html"])
        self.assertIn("Đã chỉnh sửa", updated["html"])
        self.assertNotIn("Nội dung ban đầu", updated["html"])
        self.assertIn(newer.body, updated["html"])
        self.assertEqual(self.updates(self.employer, updated["version"]).status_code, 204)

    def test_employer_can_edit_and_recall_own_message(self):
        item = self.send(actor=self.employer)
        self.client.force_login(self.employer)
        self.assertEqual(self.mutate("edit", item, "Cập nhật").status_code, 204)
        self.assertEqual(self.mutate("recall", item).status_code, 204)
        item.refresh_from_db()
        self.assertEqual(item.body, "")
        self.assertIsNotNone(item.recalled_at)

    def test_recall_file_revokes_download_and_clears_bytes_for_both(self):
        item = self.send(attachment=self.file())
        untouched = self.send(attachment=self.file())
        key = item.attachment
        self.client.force_login(self.employer)
        initial = self.updates(self.employer).json()
        self.assertEqual(initial["unread"], 2)
        self.client.force_login(self.student)
        self.assertEqual(self.mutate("recall", item).status_code, 204)
        item.refresh_from_db()
        self.assertEqual((item.body, item.attachment, item.attachment_name, item.attachment_size), ("", "", "", 0))
        self.assertFalse(StoredFile.objects.filter(pk=key).exists())
        self.assertTrue(StoredFile.objects.filter(pk=untouched.attachment).exists())
        for user in (self.student, self.employer):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url("attachment-download", item)).status_code, 404)
            updated = self.updates(user, initial["version"]).json()
            self.assertIn("Tin nhắn đã được thu hồi.", updated["html"])
            self.assertNotIn(str(item.pk) + "/edit/", updated["html"])
        self.assertEqual(updated["unread"], 1)
        self.assertEqual(get_unread_message_count(user=self.employer, application_id=self.ap.pk), 1)
        self.assertEqual(mark_conversation_as_read(user=self.employer, application_id=self.ap.pk), 1)

    def test_recall_idempotent_and_cannot_edit_after_recall(self):
        item = self.send()
        self.client.force_login(self.student)
        self.assertEqual(self.mutate("recall", item).status_code, 204)
        item.refresh_from_db()
        date = item.recalled_at
        self.assertEqual(self.mutate("recall", item).status_code, 204)
        self.assertEqual(self.mutate("edit", item, "restore").status_code, 400)
        item.refresh_from_db()
        self.assertEqual(item.recalled_at, date)
        self.assertEqual(item.body, "")

    def test_only_sender_controls_and_post_permissions(self):
        item = self.send()
        self.client.force_login(self.student)
        page = self.client.get(reverse("messaging:conversation", args=[self.ap.pk]))
        self.assertContains(page, self.url("edit", item))
        self.assertContains(page, self.url("recall", item))
        for name in ("edit", "recall"):
            self.assertEqual(self.client.get(self.url(name, item)).status_code, 405)
            self.assertEqual(self.mutate(name, item, "x", self.other_ap).status_code, 404)
        for user in (self.employer, self.data["student2"].user, self.data["company2"].user, self.data["admin"]):
            self.client.force_login(user)
            for name in ("edit", "recall"):
                self.assertIn(self.mutate(name, item, "x").status_code, (403, 404))
        self.client.force_login(self.employer)
        page = self.client.get(reverse("messaging:conversation", args=[self.ap.pk]))
        self.assertNotContains(page, self.url("edit", item))
        self.assertNotContains(page, self.url("recall", item))
        self.client.logout()
        self.assertEqual(self.mutate("recall", item).status_code, 302)
        item.refresh_from_db()
        self.assertIsNone(item.recalled_at)
        self.assertEqual(item.body, "Nội dung ban đầu")

    def test_csrf_required(self):
        item = self.send()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        for name in ("edit", "recall"):
            self.assertEqual(client.post(self.url(name, item), {"body": "x"}).status_code, 403)

    def test_edit_validates_body_and_preserves_attachment(self):
        item = self.send()
        self.client.force_login(self.student)
        for body in (" ", "a" * 3001):
            self.assertEqual(self.mutate("edit", item, body).status_code, 400)
        file_item = self.send(body="", attachment=self.file())
        self.assertEqual(self.mutate("edit", file_item, "Thêm chú thích").status_code, 204)
        self.assertEqual(self.mutate("edit", file_item, "").status_code, 204)
        file_item.refresh_from_db()
        self.assertEqual(file_item.body, "")
        self.assertTrue(StoredFile.objects.filter(pk=file_item.attachment).exists())

    def test_edit_and_recall_do_not_extend_retention(self):
        item = self.send()
        old = self.send()
        stamp = timezone.now() - timedelta(days=6)
        Message.objects.filter(pk=item.pk).update(created_at=stamp)
        Message.objects.filter(pk=old.pk).update(created_at=stamp - timedelta(days=2))
        self.client.force_login(self.student)
        self.assertEqual(self.mutate("edit", old, "x").status_code, 404)
        self.assertEqual(self.mutate("recall", old).status_code, 404)
        self.assertEqual(self.mutate("edit", item, "x").status_code, 204)
        self.assertEqual(self.mutate("recall", item).status_code, 204)
        item.refresh_from_db()
        self.assertEqual(item.created_at, stamp)
        with patch("apps.messaging.retention.timezone.now", return_value=stamp+timedelta(days=7)):
            self.assertEqual(purge_expired_messages(), 2)

    def test_closed_conversation_only_recall_allowed(self):
        item = self.send()
        self.ap.status = "WITHDRAWN"
        self.ap.save(update_fields=["status"])
        self.client.force_login(self.student)
        self.assertEqual(self.mutate("edit", item, "x").status_code, 400)
        self.assertEqual(self.mutate("recall", item).status_code, 204)

    def test_recall_rolls_back_if_file_delete_fails(self):
        item = self.send(attachment=self.file())
        from django.db.models.query import QuerySet
        original_delete = QuerySet.delete
        def fail(queryset):
            if queryset.model is StoredFile:
                raise RuntimeError("simulated failure")
            return original_delete(queryset)
        with patch.object(QuerySet, "delete", fail):
            with self.assertRaises(RuntimeError):
                recall_message(actor=self.student, application_id=self.ap.pk, message_id=item.pk)
        item.refresh_from_db()
        self.assertIsNone(item.recalled_at)
        self.assertEqual(item.body, "Nội dung ban đầu")
        self.assertTrue(StoredFile.objects.filter(pk=item.attachment).exists())

    def test_native_form_redirect_without_javascript(self):
        item = self.send()
        self.client.force_login(self.student)
        self.assertRedirects(self.mutate("edit", item, "Updated", ajax=False),
                             reverse("messaging:conversation", args=[self.ap.pk]))
        self.assertRedirects(self.mutate("recall", item, ajax=False),
                             reverse("messaging:conversation", args=[self.ap.pk]))
