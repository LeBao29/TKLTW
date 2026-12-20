"""MD077/MD080: real URL, template, private upload and admin handling workflow."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import RequestFactory
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch

from apps.applications.test_helpers import create_shared_test_data
from apps.moderation.models import Report, ReportStatus
from apps.notifications.models import Notification


@override_settings(STORAGES={
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class ReportIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        d = create_shared_test_data()
        cls.student = d["student1"].user
        cls.other_student = d["student2"].user
        cls.employer = d["company1"].user
        cls.company = d["company1"]
        cls.opportunity = d["opportunity1"]
        cls.application = d["application1"]
        cls.admin = d["admin"]
        from apps.accounts.models import User
        from apps.companies.models import CompanyStaffGrant
        cls.intake = User.objects.create_user(email="report-intake@example.org", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.company, user=cls.intake, role="INTAKE", active=True)

    def report_url(self, user):
        return reverse("moderation:report-user", args=[user.pk])

    def detail_url(self, report):
        return reverse("moderation:my-report-detail", args=[report.pk])

    def data(self, **extra):
        return {"reason_type": "harassment", "description": "Mô tả vi phạm cụ thể để quản trị viên xem xét.", **extra}

    def assert_link(self, response, url):
        self.assertContains(response, f'href="{url}"')

    def test_student_can_find_report_links(self):
        self.client.force_login(self.student)
        search_url = reverse("search:opportunity_search")
        job_url = reverse("moderation:report-opportunity", args=[self.opportunity.pk])
        company_url = self.report_url(self.employer)
        response = self.client.get(search_url, {"selected": self.opportunity.pk})
        self.assert_link(response, job_url)
        self.assert_link(response, company_url)
        for url in (
            reverse("companies:public-detail", args=[self.company.pk]),
            reverse("applications:detail", args=[self.application.pk]),
            reverse("messaging:conversation", args=[self.application.pk]),
        ):
            self.assert_link(self.client.get(url), company_url)
        self.assertContains(self.client.get(company_url), self.company.name)

    def test_employer_can_find_report_and_history_links(self):
        self.client.force_login(self.employer)
        user_url = self.report_url(self.student)
        self.assert_link(self.client.get(reverse("applications:detail", args=[self.application.pk])), user_url)
        chat_url = reverse("messaging:conversation", args=[self.application.pk])
        self.assertEqual(self.client.get(chat_url).status_code, 404)
        self.assert_link(self.client.get(reverse("companies:dashboard")), reverse("moderation:my-reports"))
        self.assertContains(self.client.get(user_url), self.application.student.full_name)
        self.client.force_login(self.intake)
        self.assert_link(self.client.get(chat_url), user_url)
        self.assertContains(self.client.get(user_url), self.application.student.full_name)

    def test_report_buttons_hidden_for_guest_and_wrong_role(self):
        url = reverse("search:opportunity_search")
        report_url = reverse("moderation:report-opportunity", args=[self.opportunity.pk])
        for user in (None, self.employer, self.admin):
            if user:
                self.client.force_login(user)
            else:
                self.client.logout()
            response = self.client.get(url, {"selected": self.opportunity.pk})
            self.assertNotContains(response, f'href="{report_url}"')
        self.client.force_login(self.employer)
        self.assertEqual(self.client.post(report_url, self.data()).status_code, 403)
        self.assertEqual(self.client.post(self.report_url(self.employer), self.data()).status_code, 404)
        self.assertFalse(Report.objects.exists())

    def test_both_roles_submit_attach_track_and_receive_admin_reply(self):
        targets = [
            (self.student, self.report_url(self.employer)),
            (self.student, reverse("moderation:report-opportunity", args=[self.opportunity.pk])),
            (self.employer, self.report_url(self.student)),
        ]
        evidence_bytes = b"%PDF-1.4\n% phase 3 sample\n"
        for reporter, url in targets:
            with self.subTest(reporter=reporter.role, url=url):
                self.client.force_login(reporter)
                response = self.client.post(url, self.data(evidence=SimpleUploadedFile("proof.pdf", evidence_bytes)))
                report = Report.objects.filter(reporter=reporter).latest("pk")
                self.assertRedirects(response, reverse("moderation:report-done", args=[report.pk]))
                self.assert_link(self.client.get(response.url), self.detail_url(report))
                self.assertTrue(Notification.objects.filter(recipient=reporter, type="REPORT_RECEIVED",
                                                              target_url=self.detail_url(report)).exists())
                self.assertContains(self.client.get(self.detail_url(report)), report.code)
                self.client.force_login(self.other_student)
                self.assertEqual(self.client.get(self.detail_url(report)).status_code, 404)
                admin_evidence = reverse("moderation:report-evidence", args=[report.pk])
                self.assertEqual(self.client.get(admin_evidence).status_code, 403)
                self.client.force_login(self.admin)
                self.assertContains(self.client.get(reverse("moderation:report-list")), report.code)
                download = self.client.get(admin_evidence)
                self.assertEqual(download.status_code, 200)
                self.assertEqual(b"".join(download.streaming_content), evidence_bytes)
                download.close()
                self.assertEqual(self.client.post(reverse("moderation:report-take", args=[report.pk])).status_code, 302)
                report.refresh_from_db()
                self.assertEqual(report.status, ReportStatus.IN_REVIEW)
                self.assertEqual(self.client.post(reverse("moderation:report-resolve", args=[report.pk]), {
                    "decision": "RESOLVED", "action": "NONE",
                    "resolution": "Ghi chú nội bộ không dành cho người gửi.",
                    "reply": "Đã tiếp nhận và xử lý báo cáo của bạn.",
                }).status_code, 302)
                report.refresh_from_db()
                self.assertEqual(report.status, ReportStatus.RESOLVED)
                self.client.force_login(reporter)
                response = self.client.get(self.detail_url(report))
                self.assertContains(response, "Đã tiếp nhận và xử lý báo cáo của bạn.")
                self.assertNotContains(response, "Ghi chú nội bộ không dành cho người gửi.")

    def test_upload_over_database_limit_returns_form_error_not_server_error(self):
        self.client.force_login(self.student)
        upload = SimpleUploadedFile("too-big.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024))
        response = self.client.post(self.report_url(self.employer), self.data(evidence=upload))
        self.assertContains(response, "tối đa 5 MB")
        self.assertTrue(response.context["form"].errors.get("evidence"))
        self.assertFalse(Report.objects.exists())

    def test_duplicate_report_blocked_without_second_record(self):
        self.client.force_login(self.student)
        url = self.report_url(self.employer)
        self.assertEqual(self.client.post(url, self.data()).status_code, 302)
        self.assertContains(self.client.post(url, self.data()), "đang được xử lý")
        self.assertEqual(Report.objects.count(), 1)

    def test_missing_private_file_during_open_is_http_404(self):
        report = Report.objects.create(
            reporter=self.student, target_user=self.employer, title="Missing evidence",
            reason="Missing private evidence", evidence=SimpleUploadedFile("proof.pdf", b"%PDF-1.4"),
        )
        request = RequestFactory().get("/")
        request.user = self.admin
        filefield = report.evidence
        with patch.object(filefield, "open", side_effect=FileNotFoundError("storage object disappeared")):
            with self.assertRaises(Http404):
                from apps.moderation.views import serve_private_file
                serve_private_file(request, filefield, action="report_evidence_viewed", target=report)
