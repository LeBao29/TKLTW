"""End-to-end incoming moderation alerts and their destination permissions."""
from datetime import timedelta

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserStatus
from apps.notifications.models import Notification
from apps.students.models import Certificate
from apps.moderation.models import Report
from config.test_settings import TEMPLATES
from .helpers import ModerationTestCase, pdf


@override_settings(ROOT_URLCONF="config.schema_test_urls", TEMPLATES=TEMPLATES)
class IncomingReviewNotificationsTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        real_notifications = override_settings(
            MODERATION_NOTIFY_FUNC="apps.notifications.services.create_notification"
        )
        real_notifications.enable()
        self.addCleanup(real_notifications.disable)
        self.superadmin = self.make_admin("super-review@example.com", superuser=True)
        from django.contrib.auth.models import Group
        from apps.accounts.specialist_roles import seed_specialist_groups
        seed_specialist_groups()
        # The merged manager should not receive certificate/legal/report alerts.
        self.user_manager = self.make_admin("user-manager@example.com", codes=())
        self.user_manager.groups.add(Group.objects.get(name="Ban quản lý người dùng"))
        self.cert_admin = self.make_admin("cert-review@example.com", codes=("moderation.verify_certificate",))
        self.company_admin = self.make_admin("company-review@example.com", codes=("moderation.verify_company",))
        self.job_admin = self.make_admin("job-review@example.com", codes=("moderation.review_opportunity",))
        self.report_admin = self.make_admin("report-review@example.com", codes=("moderation.handle_report",))
        self.make_admin("monitor-only@example.com", codes=("moderation.monitor_opportunities",))
        locked = self.make_admin("locked-review@example.com", superuser=True)
        type(locked).objects.filter(pk=locked.pk).update(status=UserStatus.LOCKED)
        inactive = self.make_admin("inactive-review@example.com", superuser=True)
        type(inactive).objects.filter(pk=inactive.pk).update(is_active=False)

    def assert_alert(self, admin, target_url, title, count=1):
        notes = Notification.objects.filter(target_url=target_url)
        self.assertEqual(set(notes.values_list("recipient_id", flat=True)), {admin.pk, self.superadmin.pk})
        self.assertEqual(notes.count(), count * 2)
        self.client.force_login(admin)
        data = self.client.get(reverse("notifications:unread-count")).json()
        self.assertEqual(data["unread_count"], count)
        self.assertEqual(data["latest_unread"]["title"], title)
        self.assertContains(self.client.get(reverse("notifications:list")), title)
        self.assertEqual(self.client.get(target_url).status_code, 200)
        self.client.force_login(self.superadmin)
        self.assertEqual(self.client.get(target_url).status_code, 200)
        self.assertContains(self.client.get(reverse("public-home")), "data-notification-bell")

    def test_certificate_submission_and_resubmission(self):
        student, profile = self.make_student()
        self.client.force_login(student)
        data = {"name": "Python", "issuer": "Training center", "evidence": pdf()}
        self.assertEqual(self.client.post(reverse("students:certificate-create"), data).status_code, 302)
        cert = Certificate.objects.get(student=profile)
        url = reverse("moderation:certificate-detail", args=[cert.pk])
        self.assert_alert(self.cert_admin, url, "Có chứng chỉ mới cần xác minh")
        self.client.force_login(student)
        self.assertEqual(self.client.post(reverse("students:certificate-edit", args=[cert.pk]),
                         {"name": "Python Advanced", "issuer": "Training center"}).status_code, 302)
        self.assert_alert(self.cert_admin, url, "Sinh viên gửi lại chứng chỉ cần xác minh", count=2)

    def test_legal_document_submission(self):
        employer, company, _ = self.make_company(document=False)
        self.client.force_login(employer)
        url = reverse("companies:legal-document")
        self.assertEqual(self.client.post(url, {"tax_code": company.tax_code, "license_no": "GP-2026", "file": pdf()}).status_code, 302)
        self.assert_alert(self.company_admin, reverse("moderation:company-detail", args=[company.pk]),
                          "Có hồ sơ pháp lý doanh nghiệp cần xác minh")

    def test_opportunity_submission_and_no_duplicate_on_invalid_repeat(self):
        job = self.make_ready_opportunity(status="DRAFT")
        self.client.force_login(job.company.user)
        action = reverse("opportunities:action", args=[job.pk])
        self.assertEqual(self.client.post(action, {"action": "submit"}).status_code, 302)
        self.assertEqual(self.client.post(action, {"action": "submit"}).status_code, 302)
        job.refresh_from_db()
        self.assertEqual(job.status, "PUBLISHED")
        self.assertFalse(Notification.objects.filter(recipient=self.job_admin).exists())

    def test_opportunity_renewal(self):
        today = timezone.localdate()
        job = self.make_ready_opportunity(status="PUBLISHED", deadline=today-timedelta(days=1))
        self.client.force_login(job.company.user)
        response = self.client.post(reverse("opportunities:action", args=[job.pk]),
                                    {"action": "renew", "deadline": today+timedelta(days=15),
                                     "end_date": today+timedelta(days=75)})
        self.assertEqual(response.status_code, 302)
        job.refresh_from_db()
        self.assertEqual(job.status, "PUBLISHED")
        self.assertFalse(Notification.objects.filter(recipient=self.job_admin).exists())

    def test_report_submission(self):
        student, _ = self.make_student()
        employer, _, _ = self.make_company()
        self.client.force_login(student)
        response = self.client.post(reverse("moderation:report-user", args=[employer.pk]),
                                    {"reason_type": "scam", "description": "Doanh nghiệp yêu cầu đóng phí trước khi học việc."})
        self.assertEqual(response.status_code, 302)
        report = Report.objects.get(reporter=student)
        self.assert_alert(self.report_admin, reverse("moderation:report-detail", args=[report.pk]),
                          "Có báo cáo vi phạm mới")
