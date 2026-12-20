from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group
from django.test import override_settings
from django.urls import reverse

from apps.accounts import rbac
from apps.accounts.specialist_roles import SPECIALIST_GROUPS, seed_specialist_groups
from apps.accounts.models import UserRole

from .base import AccountsTestCase

SPECIALIST_TEST_TEMPLATES = [{
    **settings.TEMPLATES[0],
    "DIRS": [Path(settings.BASE_DIR) / "templates", Path(settings.BASE_DIR) / "test_templates"],
}]


class SpecialistGroupTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.student = self.make_user("specialist-student@example.com")
        self.employer = self.make_user("specialist-employer@example.com", role=UserRole.EMPLOYER)

    def test_seed_creates_six_groups_and_preserves_existing_permissions(self):
        result = seed_specialist_groups()

        self.assertEqual(len(result), 6)
        self.assertEqual(set(result), set(SPECIALIST_GROUPS))
        for name, codes in SPECIALIST_GROUPS.items():
            with self.subTest(group=name):
                group = Group.objects.get(name=name)
                self.assertEqual(rbac.group_codes(group), set(codes))

        group = Group.objects.get(name=next(iter(SPECIALIST_GROUPS)))
        original_codes = rbac.group_codes(group)
        group.permissions.clear()
        kept = seed_specialist_groups()
        group.refresh_from_db()
        self.assertEqual(kept[group.name], "kept")
        self.assertEqual(rbac.group_codes(group), set())

        reset = seed_specialist_groups(reset=True)
        group.refresh_from_db()
        self.assertEqual(reset[group.name], "reset")
        self.assertEqual(rbac.group_codes(group), original_codes)

    @override_settings(ROOT_URLCONF="config.schema_test_urls", TEMPLATES=SPECIALIST_TEST_TEMPLATES)
    def test_specialist_access_boundaries(self):
        seed_specialist_groups()
        targets = {
            "Ban quản lý hồ sơ sinh viên": ("accounts_admin:student-list", {}),
            "Ban quản lý hồ sơ doanh nghiệp": ("accounts_admin:employer-list", {}),
            "Ban kiểm duyệt minh chứng": ("moderation:certificate-list", {}),
            "Ban xử lý báo cáo vi phạm": ("moderation:report-list", {}),
            "Ban quản lý danh mục": ("catalogs:skill-list", {}),
            "Ban thống kê và báo cáo": ("dashboard:trends", {}),
        }
        groups = {name: Group.objects.get(name=name) for name in SPECIALIST_GROUPS}

        for index, (group_name, (route_name, kwargs)) in enumerate(targets.items()):
            with self.subTest(group=group_name):
                user = self.make_admin(f"specialist-{index}@example.com", groups=[groups[group_name]])
                client = self.client_class()
                client.force_login(user, backend=self.BACKEND)
                self.assertEqual(client.get(reverse(route_name, kwargs=kwargs)).status_code, 200)
                for forbidden_name in ("accounts_admin:admin-list", "accounts_admin:group-list"):
                    self.assertEqual(client.get(reverse(forbidden_name)).status_code, 403)

                wrong_group = groups[next(name for name in groups if name != group_name)]
                wrong_user = self.make_admin(f"wrong-specialist-{index}@example.com", groups=[wrong_group])
                wrong_client = self.client_class()
                wrong_client.force_login(wrong_user, backend=self.BACKEND)
                self.assertEqual(wrong_client.get(reverse(route_name, kwargs=kwargs)).status_code, 403)

    @override_settings(ROOT_URLCONF="config.schema_test_urls", TEMPLATES=SPECIALIST_TEST_TEMPLATES)
    def test_merged_roles_and_scoped_report_action(self):
        seed_specialist_groups()
        company = self.make_admin("company-manager@example.com", groups=[Group.objects.get(name="Ban quản lý hồ sơ doanh nghiệp")])
        evidence = self.make_admin("proof-reviewer@example.com", groups=[Group.objects.get(name="Ban kiểm duyệt minh chứng")])
        report = self.make_admin("incident-reviewer@example.com", groups=[Group.objects.get(name="Ban xử lý báo cáo vi phạm")])
        self.assertFalse(company.has_perm("moderation.verify_company"))
        self.assertTrue(evidence.has_perm("moderation.verify_company"))
        self.assertTrue(evidence.has_perm("moderation.verify_certificate"))
        self.assertFalse(evidence.has_perm("accounts.manage_companies"))
        self.assertTrue(report.has_perm("moderation.moderate_content"))
        self.assertTrue(report.has_perm("moderation.lock_reported_account"))
        self.assertFalse(report.has_perm("accounts.manage_students"))
        self.assertFalse(report.has_perm("moderation.review_opportunity"))
        from apps.moderation.models import Report
        from apps.moderation.report_services import take_report, resolve_report
        incident=Report.objects.create(reporter=self.student,target_user=self.employer,title="Vi phạm",reason="Báo cáo thử nghiệm")
        take_report(actor=report, report_id=incident.pk)
        resolve_report(actor=report, report_id=incident.pk, decision="RESOLVED", resolution="Báo cáo được xác nhận.",action="LOCK_ACCOUNT")
        self.employer.refresh_from_db()
        self.assertEqual(self.employer.status,"LOCKED")
        self.client.force_login(report)
        self.assertEqual(self.client.get(reverse("accounts_admin:employer-list")).status_code,403)
