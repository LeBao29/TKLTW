from django.apps import apps
from django.urls import reverse

from apps.accounts.admin_services import AdminActionError
from apps.moderation import services
from apps.moderation.models import AuditLog

from .helpers import NOTIFICATIONS, ModerationTestCase, pdf

VERIFY = "moderation.verify_certificate"


class ReviewCertificateServiceTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_admin(codes=[VERIFY])
        self.student, self.profile = self.make_student()

    def review(self, cert, decision="VERIFIED", note="", actor=None):
        return services.review_certificate(actor=actor or self.admin, certificate_id=cert.pk, decision=decision, note=note)

    def test_verify_records_reviewer_time_audit_and_notifies_student(self):
        cert = self.make_certificate(self.profile)
        result = self.review(cert, note="Khớp thông tin")
        self.assertEqual((result.status, result.reviewed_by_id, result.review_note), ("VERIFIED", self.admin.pk, "Khớp thông tin"))
        self.assertIsNotNone(result.reviewed_at)
        row = AuditLog.objects.get(action="certificate_verified")
        self.assertEqual((row.actor_id, row.target_type, row.target_id), (self.admin.pk, "students.Certificate", cert.pk))
        self.assertEqual(NOTIFICATIONS[0]["recipient"], self.student)
        self.assertIn("đã được xác minh", NOTIFICATIONS[0]["title"])

    def test_reject_requires_reason(self):
        cert = self.make_certificate(self.profile)
        with self.assertRaises(AdminActionError):
            self.review(cert, "REJECTED", note="ngắn")
        self.assertEqual(apps.get_model("students", "Certificate").objects.get().status, "PENDING")
        self.review(cert, "REJECTED", note="Tệp minh chứng bị mờ, không đọc được")
        self.assertIn("Lý do", NOTIFICATIONS[0]["body"])

    def test_cannot_verify_without_valid_evidence(self):
        no_file = self.make_certificate(self.profile, evidence=False)
        with self.assertRaises(AdminActionError) as ctx:
            self.review(no_file)
        self.assertEqual(ctx.exception.code, "invalid")
        # có thể từ chối khi thiếu minh chứng
        self.review(no_file, "REJECTED", note="Không có tệp minh chứng đính kèm")
        bad = self.make_certificate(self.profile, name="Docx")
        bad.evidence.name = "students/evidence/x.docx"
        bad.save()
        with self.assertRaises(AdminActionError):
            self.review(bad)

    def test_missing_stored_file_is_not_valid(self):
        cert = self.make_certificate(self.profile)
        cert.evidence.storage.delete(cert.evidence.name)
        with self.assertRaises(AdminActionError):
            self.review(cert)

    def test_only_pending_can_be_decided_once(self):
        cert = self.make_certificate(self.profile)
        self.review(cert)
        for decision, note in (("VERIFIED", ""), ("REJECTED", "Đổi ý, từ chối hồ sơ này")):
            with self.assertRaises(AdminActionError) as ctx:
                self.review(cert, decision, note)
            self.assertEqual(ctx.exception.code, "conflict")
        self.assertEqual(AuditLog.objects.filter(action__startswith="certificate_").count(), 1)

    def test_permission_and_input_checks(self):
        cert = self.make_certificate(self.profile)
        with self.assertRaises(AdminActionError) as ctx:
            self.review(cert, actor=self.make_admin("khac@example.com", codes=["moderation.verify_company"]))
        self.assertEqual(ctx.exception.code, "forbidden")
        with self.assertRaises(AdminActionError):
            self.review(cert, "MAYBE")
        with self.assertRaises(AdminActionError) as ctx:
            services.review_certificate(actor=self.admin, certificate_id=999999, decision="VERIFIED")
        self.assertEqual(ctx.exception.code, "not_found")

    def test_notification_failure_does_not_undo_decision(self):
        cert = self.make_certificate(self.profile)
        with self.settings(MODERATION_NOTIFY_FUNC="apps.moderation.tests.helpers.not_a_function"):
            self.review(cert)
        self.assertEqual(apps.get_model("students", "Certificate").objects.get().status, "VERIFIED")


class CertificateViewTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.make_admin(codes=[VERIFY]))
        self.student, self.profile = self.make_student()
        self.cert = self.make_certificate(self.profile)

    def test_list_defaults_to_pending_filters_and_searches(self):
        done = self.make_certificate(self.profile, name="Đã xong")
        services.review_certificate(actor=self.admin, certificate_id=done.pk, decision="VERIFIED")
        url = reverse("moderation:certificate-list")
        resp = self.client.get(url)
        self.assertContains(resp, "Python Fundamentals")
        self.assertNotContains(resp, "Đã xong")
        self.assertContains(self.client.get(url, {"status": "ALL"}), "Đã xong")
        self.assertContains(self.client.get(url, {"q": "Nguyễn"}), "Python Fundamentals")
        self.assertContains(self.client.get(url, {"q": "khongco"}), "Không có hồ sơ nào")

    def test_verified_tab_lists_only_verified_and_allows_read_only_review(self):
        done = self.make_certificate(self.profile, name="Chứng chỉ Django")
        rejected = self.make_certificate(self.profile, name="Chứng chỉ bị từ chối")
        services.review_certificate(actor=self.admin, certificate_id=done.pk, decision="VERIFIED", note="Minh chứng hợp lệ")
        services.review_certificate(actor=self.admin, certificate_id=rejected.pk, decision="REJECTED", note="Không khớp tên sinh viên")
        url = reverse("moderation:certificate-list")
        resp = self.client.get(url, {"status": "VERIFIED"})
        self.assertEqual(resp.context["selected_status"], "VERIFIED")
        self.assertContains(resp, "Chứng chỉ Django")
        self.assertContains(resp, "Xem lại")
        self.assertContains(resp, self.admin.email)
        self.assertNotContains(resp, "Python Fundamentals")
        self.assertNotContains(resp, "Chứng chỉ bị từ chối")
        self.assertContains(self.client.get(url, {"status": "VERIFIED", "q": "Django"}), "Chứng chỉ Django")
        self.assertNotContains(self.client.get(url, {"status": "VERIFIED", "q": "Python"}), "Chứng chỉ Django")
        detail = self.client.get(reverse("moderation:certificate-detail", args=[done.pk]))
        self.assertContains(detail, url + "?status=VERIFIED")
        self.assertContains(detail, "Minh chứng hợp lệ")
        self.assertContains(detail, reverse("moderation:certificate-evidence", args=[done.pk]))
        self.assertNotContains(detail, "Ghi nhận quyết định")
        evidence = self.client.get(reverse("moderation:certificate-evidence", args=[done.pk]))
        self.assertEqual(evidence.status_code, 200)
        b"".join(evidence.streaming_content)

    def test_decision_flow_via_form(self):
        url = reverse("moderation:certificate-detail", args=[self.cert.pk])
        resp = self.client.post(url, {"decision": "REJECTED", "note": "x"})
        self.assertContains(resp, "ít nhất 10 ký tự")
        resp = self.client.post(url, {"decision": "VERIFIED", "note": ""})
        self.assertRedirects(resp, reverse("moderation:certificate-list"))
        self.cert.refresh_from_db()
        self.assertEqual(self.cert.status, "VERIFIED")
        # lần hai: không còn form, trả lỗi xung đột nếu cố gửi lại
        resp = self.client.post(url, {"decision": "REJECTED", "note": "Từ chối sau khi đã xác minh"})
        self.assertContains(resp, "đã được xử lý")

    def test_evidence_download_is_private_inline_and_logged(self):
        resp = self.client.get(reverse("moderation:certificate-evidence", args=[self.cert.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", resp["Cache-Control"])
        b"".join(resp.streaming_content)
        self.assertTrue(AuditLog.objects.filter(action="certificate_evidence_viewed", actor=self.admin).exists())

    def test_missing_evidence_redirects_to_detail(self):
        cert = self.make_certificate(self.profile, evidence=False)
        self.assertRedirects(self.client.get(reverse("moderation:certificate-evidence", args=[cert.pk])), reverse("moderation:certificate-detail", args=[cert.pk]))

    def test_lost_evidence_shows_warning(self):
        self.cert.evidence.storage.delete(self.cert.evidence.name)
        detail = reverse("moderation:certificate-detail", args=[self.cert.pk])
        self.assertContains(self.client.get(detail), "Tệp không còn trong bộ lưu trữ")
        self.assertRedirects(self.client.get(reverse("moderation:certificate-evidence", args=[self.cert.pk])), detail)

    def test_access_control(self):
        urls = [reverse("moderation:certificate-list"), reverse("moderation:certificate-detail", args=[self.cert.pk]),
                reverse("moderation:certificate-evidence", args=[self.cert.pk])]
        self.client.logout()
        for url in urls:
            self.assertIn(reverse("accounts:admin-login"), self.client.get(url).url)
        self.login_as(self.student)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.login_as(self.make_admin("khac@example.com", codes=["moderation.verify_company"]))
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
