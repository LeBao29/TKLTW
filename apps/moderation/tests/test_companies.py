from django.apps import apps
from django.urls import reverse

from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import UserStatus
from apps.moderation import services
from apps.moderation.models import AuditLog

from .helpers import NOTIFICATIONS, ModerationTestCase, pdf

VERIFY = "moderation.verify_company"


def company_status(company):
    return type(company).objects.get(pk=company.pk).status


class ReviewCompanyServiceTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_admin(codes=[VERIFY])

    def review(self, company, decision="VERIFIED", note=""):
        return services.review_company(actor=self.admin, company_id=company.pk, decision=decision, note=note)

    def test_verify_updates_company_and_latest_document(self):
        user, company, doc = self.make_company()
        LegalDocument = apps.get_model("companies", "LegalDocument")
        newer = LegalDocument.objects.create(company=company, license_no="GP-002", file=pdf("moi.pdf"))
        self.review(company, note="Đã đối chiếu MST")
        self.assertEqual(company_status(company), "VERIFIED")
        newer.refresh_from_db(); doc.refresh_from_db()
        self.assertEqual((newer.status, newer.reviewed_by_id, newer.review_note), ("VERIFIED", self.admin.pk, "Đã đối chiếu MST"))
        self.assertIsNotNone(newer.reviewed_at)
        self.assertEqual(doc.status, "PENDING")  # bản cũ không bị đụng tới
        self.assertEqual(NOTIFICATIONS[0]["recipient"], user)
        row = AuditLog.objects.get(action="company_verified")
        self.assertEqual((row.target_type, row.actor_id), ("companies.CompanyProfile", self.admin.pk))

    def test_reject_needs_reason_and_stores_it(self):
        _u, company, doc = self.make_company()
        with self.assertRaises(AdminActionError):
            self.review(company, "REJECTED", "ngắn")
        self.review(company, "REJECTED", "Giấy phép hết hạn từ năm 2023")
        doc.refresh_from_db()
        self.assertEqual((company_status(company), doc.status, doc.review_note), ("REJECTED", "REJECTED", "Giấy phép hết hạn từ năm 2023"))
        self.assertIn("Giấy phép hết hạn", NOTIFICATIONS[0]["body"])

    def test_reject_works_even_without_document(self):
        _u, company, _d = self.make_company(document=False)
        self.review(company, "REJECTED", "Chưa nộp giấy tờ pháp lý")
        self.assertEqual(company_status(company), "REJECTED")

    def test_verify_preconditions(self):
        cases = {
            "thiếu giấy tờ": dict(document=False),
            "sai định dạng": dict(doc_name="gp.docx"),
            "tài khoản chưa xác thực": dict(account_status=UserStatus.PENDING),
            "tài khoản bị khóa": dict(account_status=UserStatus.LOCKED),
            "MST sai": dict(tax_code="123"),
        }
        for i, (label, kwargs) in enumerate(cases.items()):
            _u, company, _d = self.make_company(email=f"c{i}@example.com", name=f"C{i}", **{"tax_code": f"01234567{i:02d}", **kwargs})
            with self.assertRaises(AdminActionError, msg=label):
                self.review(company)
            self.assertEqual(company_status(company), "PENDING", label)
        self.assertFalse(AuditLog.objects.filter(action="company_verified").exists())

    def test_single_decision_and_permissions(self):
        _u, company, _d = self.make_company()
        self.review(company)
        with self.assertRaises(AdminActionError) as ctx:
            self.review(company, "REJECTED", "Từ chối sau khi đã xác thực")
        self.assertEqual(ctx.exception.code, "conflict")
        _u2, other, _d2 = self.make_company("dn2@example.com", "Khác", "0123456780")
        with self.assertRaises(AdminActionError) as ctx:
            services.review_company(actor=self.make_admin("k@example.com", codes=["moderation.verify_certificate"]),
                                    company_id=other.pk, decision="VERIFIED")
        self.assertEqual(ctx.exception.code, "forbidden")


class CompanyViewTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.make_admin(codes=[VERIFY]))
        self.user, self.company, self.doc = self.make_company()

    def test_list_search_and_detail(self):
        url = reverse("moderation:company-list")
        self.assertContains(self.client.get(url), "Studio North")
        self.assertContains(self.client.get(url, {"q": "0123456789"}), "Studio North")
        self.assertContains(self.client.get(url, {"q": "zzz"}), "Không có doanh nghiệp nào")
        detail = self.client.get(reverse("moderation:company-detail", args=[self.company.pk]))
        self.assertContains(detail, "GP-001")
        self.assertContains(detail, reverse("moderation:legal-document-file", args=[self.doc.pk]))

    def test_decision_via_form(self):
        url = reverse("moderation:company-detail", args=[self.company.pk])
        self.assertContains(self.client.post(url, {"decision": "REJECTED", "note": ""}), "ít nhất 10 ký tự")
        self.assertRedirects(self.client.post(url, {"decision": "VERIFIED"}), reverse("moderation:company-list"))
        self.assertEqual(company_status(self.company), "VERIFIED")

    def test_legal_document_is_private_and_logged(self):
        url = reverse("moderation:legal-document-file", args=[self.doc.pk])
        resp = self.client.get(url)
        self.assertEqual((resp.status_code, resp["Content-Type"]), (200, "application/pdf"))
        b"".join(resp.streaming_content)
        self.assertTrue(AuditLog.objects.filter(action="legal_document_viewed").exists())
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
        self.login_as(self.user)  # chính doanh nghiệp cũng không tải qua cổng quản trị
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login_as(self.make_admin("k@example.com", codes=["moderation.verify_certificate"]))
        self.assertEqual(self.client.get(url).status_code, 403)
