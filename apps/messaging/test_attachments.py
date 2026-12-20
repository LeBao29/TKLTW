from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.applications.test_helpers import create_shared_test_data, create_test_application
from apps.mediafiles.models import StoredFile
from core.file_limits import MAX_PRIVATE_FILE_BYTES
from .models import Message
from .retention import purge_expired_messages
from .services import send_message


class AttachmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.d = create_shared_test_data()
        cls.ap = cls.d["application1"]
        cls.student = cls.d["student1"].user
        from apps.accounts.models import User
        from apps.companies.models import CompanyStaffGrant
        cls.employer = User.objects.create_user(email="chat-intake@example.org", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.d["company1"], user=cls.employer, role="INTAKE", active=True)
        cls.other_ap = create_test_application(cls.d["student1"], cls.d["opportunity2"])

    def pdf(self, name="minh-chung.pdf", content=b"%PDF-1.4\n%%EOF"):
        return SimpleUploadedFile(name, content, content_type="application/pdf")

    def png(self):
        out = BytesIO()
        Image.new("RGB", (4, 4)).save(out, format="PNG")
        return SimpleUploadedFile("ảnh.png", out.getvalue())

    def send(self, file=None, actor=None, body=""):
        return send_message(actor=actor or self.student, application_id=self.ap.pk,
                            body=body, attachment=file)

    def chat(self):
        return reverse("messaging:conversation", args=[self.ap.pk])

    def url(self, msg, ap=None):
        return reverse("messaging:attachment-download", args=[(ap or self.ap).pk, msg.pk])

    def test_file_only_post_and_download_by_both_parties(self):
        self.client.force_login(self.student)
        upload = self.pdf()
        data = upload.read()
        upload.seek(0)
        res = self.client.post(self.chat(), {"body": "", "attachment": upload})
        self.assertRedirects(res, self.chat())
        item = Message.objects.get()
        self.assertEqual(item.body, "")
        self.assertEqual(item.attachment_size, len(data))
        self.assertEqual(bytes(StoredFile.objects.get(pk=item.attachment).content), data)
        for user in (self.student, self.employer):
            self.client.force_login(user)
            self.assertContains(self.client.get(self.chat()), self.url(item))
            res = self.client.get(self.url(item) + "?preview=1")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res["Content-Type"], "application/pdf")
            self.assertIn("attachment;", res["Content-Disposition"])
            self.assertIn("no-store", res["Cache-Control"])
            self.assertEqual(b"".join(res.streaming_content), data)
            res.close()

    def test_image_with_text_and_live_updates(self):
        item = self.send(self.png(), self.employer, body="Xin chào")
        self.client.force_login(self.student)
        response = self.client.get(reverse("messaging:updates", args=[self.ap.pk]), {"user": self.student.pk})
        self.assertIn("Xin chào", response.json()["html"])
        self.assertIn(self.url(item) + "?preview=1", response.json()["html"])
        response = self.client.get(self.url(item) + "?preview=1")
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn("inline;", response["Content-Disposition"])
        response.close()

    def test_download_permissions(self):
        item = self.send(self.pdf())
        self.assertEqual(self.client.get(self.url(item)).status_code, 302)
        for user in (self.d["student2"].user, self.d["company2"].user, self.d["admin"]):
            self.client.force_login(user)
            self.assertIn(self.client.get(self.url(item)).status_code, (403, 404))
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url(item, self.other_ap)).status_code, 404)
        self.assertEqual(self.client.post(self.url(item)).status_code, 405)

    def test_unsupported_or_corrupt_files_rejected(self):
        for file in (self.pdf("bad.exe"), self.pdf("fake.jpg"), self.pdf("fake.pdf", b"html"),
                     self.pdf("bad.docx", b"not zip"), self.pdf("empty.pdf", b""),
                     self.pdf("large.pdf", b"%PDF-" + b"x" * MAX_PRIVATE_FILE_BYTES)):
            with self.subTest(name=file.name), self.assertRaises(ValidationError):
                self.send(file)
        self.assertFalse(Message.objects.exists())
        self.assertFalse(StoredFile.objects.exists())

    def test_size_boundary_and_office_packages(self):
        item = self.send(self.pdf(content=b"%PDF-" + b"x" * (MAX_PRIVATE_FILE_BYTES - 5)))
        self.assertEqual(item.attachment_size, MAX_PRIVATE_FILE_BYTES)
        for ext, member in (("docx", "word/document.xml"), ("xlsx", "xl/workbook.xml")):
            out = BytesIO()
            with ZipFile(out, "w") as z:
                z.writestr("[Content_Types].xml", "<Types/>")
                z.writestr(member, "<test/>")
            self.assertTrue(self.send(SimpleUploadedFile("file." + ext, out.getvalue())).attachment)

    def test_multiple_and_empty_post_rejected(self):
        self.client.force_login(self.student)
        response = self.client.post(self.chat(), {"attachment": [self.pdf(), self.pdf()]})
        self.assertContains(response, "Mỗi tin nhắn chỉ được gửi một tệp.")
        self.assertContains(self.client.post(self.chat(), {"body": " "}), "Vui lòng nhập tin nhắn hoặc chọn tệp.")
        self.assertFalse(Message.objects.exists())

    def test_failed_notification_rolls_back_file(self):
        with patch("apps.messaging.services.create_notification", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                self.send(self.pdf())
        self.assertFalse(Message.objects.exists())
        self.assertFalse(StoredFile.objects.exists())

    def test_expiry_and_cleanup(self):
        expired = self.send(self.pdf())
        fresh = self.send(self.pdf())
        Message.objects.filter(pk=expired.pk).update(created_at=timezone.now()-timedelta(days=7))
        StoredFile.objects.create(name="other.pdf", content=b"other", size=5)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url(expired)).status_code, 404)
        purge_expired_messages()
        self.assertFalse(Message.objects.filter(pk=expired.pk).exists())
        self.assertFalse(StoredFile.objects.filter(pk=expired.attachment).exists())
        self.assertTrue(StoredFile.objects.filter(pk=fresh.attachment).exists())
        self.assertTrue(StoredFile.objects.filter(pk="other.pdf").exists())
        fresh.delete()
        self.assertFalse(StoredFile.objects.filter(pk=fresh.attachment).exists())

    def test_missing_bytes_and_text_only(self):
        item = self.send(self.pdf())
        StoredFile.objects.filter(pk=item.attachment).delete()
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url(item)).status_code, 404)
        text = self.send(body="Text only")
        self.assertEqual(self.client.get(self.url(text)).status_code, 404)

    def test_closed_conversation_cannot_send_attachment(self):
        self.ap.status = "WITHDRAWN"
        self.ap.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            self.send(self.pdf())
        self.assertFalse(StoredFile.objects.exists())
