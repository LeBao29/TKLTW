from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import UserRole, UserStatus
from apps.moderation import services
from apps.moderation.models import AuditLog, Report
from apps.moderation.validators import MAX_UPLOAD_BYTES

from .helpers import NOTIFICATIONS, PNG, ModerationTestCase, pdf

DESC = "Doanh nghiệp yêu cầu nộp phí 500.000đ trước khi nhận vào thực tập."


class SubmitReportServiceTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.student, _p = self.make_student()
        self.company_user, self.company, _d = self.make_company()

    def submit(self, **kw):
        kw.setdefault("reporter", self.student)
        kw.setdefault("reason_type", "scam")
        kw.setdefault("description", DESC)
        if "target_opportunity" not in kw:
            kw.setdefault("target_user", self.company_user)
        return services.submit_report(**kw)

    def test_user_target_success(self):
        report = self.submit(evidence=pdf())
        self.assertEqual((report.status, report.reporter, report.target_user), ("OPEN", self.student, self.company_user))
        self.assertEqual(report.title, "Lừa đảo / yêu cầu đóng phí")
        self.assertTrue(report.evidence)
        self.assertRegex(report.code, r"^RPT-\d{4}-\d{6}$")
        self.assertIn(report.code, NOTIFICATIONS[0]["body"])
        row = AuditLog.objects.get(action="report_submitted")
        self.assertEqual((row.actor_id, row.target_type, row.target_id), (self.student.pk, "moderation.Report", report.pk))

    def test_new_report_notifies_only_authorized_admins(self):
        authorized = self.make_admin("report-handler@example.com", codes=("moderation.handle_report",))
        unauthorized = self.make_admin("report-no-permission@example.com")
        report = self.submit()
        self.assertEqual({note["recipient"].pk for note in NOTIFICATIONS}, {self.student.pk, authorized.pk})
        self.assertNotIn(unauthorized.pk, {note["recipient"].pk for note in NOTIFICATIONS})
        alert = next(note for note in NOTIFICATIONS if note["recipient"] == authorized)
        self.assertEqual(alert["target_url"], reverse("moderation:report-detail", args=[report.pk]))

    def test_opportunity_target_success(self):
        opp = self.make_opportunity(self.company)
        report = self.submit(target_opportunity=opp)
        self.assertEqual((report.target_opportunity, report.target_user), (opp, None))

    def test_exactly_one_target(self):
        opp = self.make_opportunity(self.company)
        for kw in ({"target_user": None, "target_opportunity": None}, {"target_user": self.company_user, "target_opportunity": opp}):
            with self.assertRaises(AdminActionError):
                self.submit(**kw)

    def test_validation(self):
        for kw in ({"reason_type": "bogus"}, {"description": "quá ngắn"}):
            with self.assertRaises(AdminActionError):
                self.submit(**kw)
        self.assertFalse(Report.objects.exists())

    def test_target_rules(self):
        other_student, _p = self.make_student("sv2@example.com", "B")
        admin = self.make_admin()
        locked = self.make_user("lk@example.com", role=UserRole.EMPLOYER, status=UserStatus.LOCKED)
        for target in (self.student, other_student, admin, locked):
            with self.assertRaises(AdminActionError, msg=target.email):
                self.submit(target_user=target)

    def test_reporter_must_be_active_student_or_employer(self):
        with self.assertRaises(AdminActionError) as ctx:
            self.submit(reporter=self.make_admin())
        self.assertEqual(ctx.exception.code, "forbidden")
        with self.assertRaises(AdminActionError):
            self.submit(reporter=self.make_user("p@example.com", status=UserStatus.PENDING))

    def test_duplicate_open_report_blocked_but_allowed_after_resolution(self):
        first = self.submit()
        with self.assertRaises(AdminActionError) as ctx:
            self.submit()
        self.assertIn("đang được xử lý", ctx.exception.message)
        Report.objects.filter(pk=first.pk).update(status="RESOLVED")
        self.submit()
        self.assertEqual(Report.objects.count(), 2)

    def test_daily_limit(self):
        for i in range(services.MAX_REPORTS_PER_DAY):
            _u, company, _d = self.make_company(f"c{i}@example.com", f"C{i}", f"01234567{i:02d}")
            self.submit(target_opportunity=self.make_opportunity(company))
        with self.assertRaises(AdminActionError) as ctx:
            self.submit()
        self.assertIn("quá nhiều báo cáo", ctx.exception.message)

    def test_employer_can_report_students_for_md080(self):
        employer = self.company_user
        report = services.submit_report(reporter=employer, reason_type="harassment", description=DESC, target_user=self.student)
        self.assertEqual(report.reporter, employer)

    def test_display_name_hides_contact_details(self):
        self.assertEqual(services.display_name(self.company_user), "Studio North")
        self.assertNotIn("@", services.display_name(self.make_user("lạ@example.com")))


class ReportViewTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.student, _p = self.make_student()
        self.company_user, self.company, _d = self.make_company()
        self.login_as(self.student)

    def url(self):
        return reverse("moderation:report-user", args=[self.company_user.pk])

    def data(self, **extra):
        return {"reason_type": "scam", "description": DESC, **extra}

    def test_form_shows_target_without_email(self):
        resp = self.client.get(self.url())
        self.assertContains(resp, "Studio North")
        self.assertNotContains(resp, "dn@example.com")

    def test_submit_with_evidence_and_done_page(self):
        resp = self.client.post(self.url(), self.data(evidence=SimpleUploadedFile("a.png", PNG)))
        report = Report.objects.get()
        self.assertRedirects(resp, reverse("moderation:report-done", args=[report.pk]))
        self.assertContains(self.client.get(resp.url), report.code)

    def test_opportunity_form(self):
        opp = self.make_opportunity(self.company)
        url = reverse("moderation:report-opportunity", args=[opp.pk])
        self.assertContains(self.client.get(url), "Python Developer Intern")
        self.assertEqual(self.client.post(url, self.data()).status_code, 302)
        self.assertEqual(Report.objects.get().target_opportunity, opp)

    def test_evidence_validation(self):
        bad = {
            "đuôi lạ": SimpleUploadedFile("a.exe", b"MZ"),
            "nội dung giả": SimpleUploadedFile("a.pdf", b"khong phai pdf"),
            "quá lớn": SimpleUploadedFile("a.pdf", b"%PDF-" + b"0" * MAX_UPLOAD_BYTES),
        }
        for label, upload in bad.items():
            resp = self.client.post(self.url(), self.data(evidence=upload))
            self.assertEqual(resp.status_code, 200, label)
            self.assertTrue(resp.context["form"].errors.get("evidence"), label)
        self.assertFalse(Report.objects.exists())

    def test_form_and_service_errors_are_shown(self):
        self.assertContains(self.client.post(self.url(), self.data(description="ngắn")), "ít nhất 20 ký tự")
        self.client.post(self.url(), self.data())
        self.assertContains(self.client.post(self.url(), self.data()), "đang được xử lý")
        self.assertEqual(Report.objects.count(), 1)

    def test_students_report_employers_only(self):
        self.assertEqual(self.client.get(reverse("moderation:report-user", args=[self.student.pk])).status_code, 404)
        self.login_as(self.company_user)
        self.assertEqual(self.client.get(self.url()).status_code, 404)  # doanh nghiệp không báo cáo doanh nghiệp
        self.client.logout()
        self.assertIn(reverse("accounts:login"), self.client.get(self.url()).url)

    def test_done_page_only_for_owner(self):
        self.client.post(self.url(), self.data())
        report = Report.objects.get()
        other, _p = self.make_student("sv2@example.com", "B")
        self.login_as(other)
        self.assertEqual(self.client.get(reverse("moderation:report-done", args=[report.pk])).status_code, 404)

    def test_report_view_has_no_email_side_effect(self):
        self.client.post(self.url(), self.data())
        self.assertEqual(mail.outbox, [])
