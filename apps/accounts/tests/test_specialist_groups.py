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

    def test_seed_creates_four_groups_and_preserves_existing_permissions(self):
        result = seed_specialist_groups()

        self.assertEqual(len(result), 4)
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
            "Ban quản lý người dùng": ("accounts_admin:student-list", "accounts_admin:employer-list"),
            "Ban kiểm duyệt minh chứng": ("moderation:certificate-list", "moderation:company-list"),
            "Ban xử lý báo cáo vi phạm": ("moderation:report-list",),
            "Ban quản lý danh mục": ("catalogs:skill-list",),
        }
        groups = {name: Group.objects.get(name=name) for name in SPECIALIST_GROUPS}

        for index, (group_name, route_names) in enumerate(targets.items()):
            with self.subTest(group=group_name):
                user = self.make_admin(f"specialist-{index}@example.com", groups=[groups[group_name]])
                client = self.client_class()
                client.force_login(user, backend=self.BACKEND)
                for route_name in route_names:
                    self.assertEqual(client.get(reverse(route_name)).status_code, 200)
                for forbidden_name in ("accounts_admin:admin-list", "accounts_admin:group-list", "dashboard:trends", "dashboard:users", "dashboard:opportunities", "dashboard:applications"):
                    self.assertEqual(client.get(reverse(forbidden_name)).status_code, 403)

                wrong_group = groups[next(name for name in groups if name != group_name)]
                wrong_user = self.make_admin(f"wrong-specialist-{index}@example.com", groups=[wrong_group])
                wrong_client = self.client_class()
                wrong_client.force_login(wrong_user, backend=self.BACKEND)
                for route_name in route_names:
                    self.assertEqual(wrong_client.get(reverse(route_name)).status_code, 403)

    @override_settings(ROOT_URLCONF="config.schema_test_urls", TEMPLATES=SPECIALIST_TEST_TEMPLATES)
    def test_merged_roles_and_scoped_report_action(self):
        seed_specialist_groups()
        company = self.make_admin("company-manager@example.com", groups=[Group.objects.get(name="Ban quản lý người dùng")])
        evidence = self.make_admin("proof-reviewer@example.com", groups=[Group.objects.get(name="Ban kiểm duyệt minh chứng")])
        report = self.make_admin("incident-reviewer@example.com", groups=[Group.objects.get(name="Ban xử lý báo cáo vi phạm")])
        self.assertTrue(company.has_perm("accounts.manage_students"))
        self.assertTrue(company.has_perm("accounts.manage_companies"))
        self.assertFalse(company.has_perm("moderation.verify_certificate"))
        self.assertFalse(company.has_perm("moderation.handle_report"))
        self.assertFalse(company.has_perm("accounts.manage_permissions"))
        self.assertFalse(company.has_perm("moderation.verify_company"))
        from apps.accounts.admin_services import change_account_status
        from django.utils import timezone
        for target in (self.student, self.employer):
            target.verified_at = timezone.now()
            target.save(update_fields=["verified_at"])
            change_account_status(actor=company, target_id=target.pk, role=target.role,
                                  action="lock", reason="Kiểm tra phân quyền", notify=False)
            self.assertEqual(self.fresh(target).status, "LOCKED")
            change_account_status(actor=company, target_id=target.pk, role=target.role,
                                  action="unlock", reason="Kiểm tra phân quyền", notify=False)
            self.assertEqual(self.fresh(target).status, "ACTIVE")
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

    def test_merge_moves_members_preserves_direct_permissions_and_custom_groups(self):
        from importlib import import_module
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection

        migration = import_module("apps.accounts.migrations.0005_merge_user_management_groups")
        student_old = Group.objects.create(name=migration.LEGACY_NAMES[0])
        company_old = Group.objects.create(name=migration.LEGACY_NAMES[1])
        student_old.permissions.set(rbac.permissions_for(["accounts.manage_students", "accounts.manage_permissions"]))
        company_old.permissions.set(rbac.permissions_for(["accounts.manage_companies"]))
        custom = Group.objects.create(name="Nhóm tùy chỉnh")
        custom.permissions.set(rbac.permissions_for(["dashboard.view_statistics"]))
        first = self.make_admin("old-student@example.com", groups=[student_old, custom],
                                codes=["moderation.verify_certificate"])
        second = self.make_admin("old-company@example.com", groups=[company_old])
        both = self.make_admin("old-both@example.com", groups=[student_old, company_old])
        boss = self.make_admin("old-boss@example.com", superuser=True)
        other = self.make_admin("other-custom@example.com", groups=[custom])
        original_ids = [u.pk for u in (first, second, both, boss, other)]
        migration.merge_user_management_groups(apps, SimpleNamespace(connection=connection))
        self.assertFalse(Group.objects.filter(name__in=migration.LEGACY_NAMES).exists())
        merged = Group.objects.get(name=migration.MERGED_NAME)
        self.assertEqual(rbac.group_codes(merged), {"accounts.manage_students", "accounts.manage_companies"})
        self.assertEqual(set(merged.user_set.values_list("pk", flat=True)), {first.pk, second.pk, both.pk})
        self.assertEqual([self.fresh(u).pk for u in (first, second, both, boss, other)], original_ids)
        self.assertEqual(set(self.fresh(first).groups.values_list("name", flat=True)), {custom.name, merged.name})
        self.assertEqual(rbac.user_direct_codes(self.fresh(first)), {"moderation.verify_certificate"})
        self.assertFalse(self.fresh(second).has_perm("accounts.manage_permissions"))
        self.assertFalse(self.fresh(first).has_perm("accounts.manage_permissions"))
        self.assertTrue(self.fresh(boss).is_superuser)
        self.assertEqual(list(self.fresh(other).groups.all()), [custom])
        self.assertEqual(rbac.group_codes(custom), {"dashboard.view_statistics"})
        self.assertEqual(set(seed_specialist_groups()), set(SPECIALIST_GROUPS))
        self.assertFalse(Group.objects.filter(name__in=migration.LEGACY_NAMES).exists())

    def test_retire_statistics_keeps_users_and_other_memberships(self):
        from importlib import import_module
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection

        old = Group.objects.create(name="Ban thống kê và báo cáo")
        old.permissions.set(rbac.permissions_for(["dashboard.view_statistics", "dashboard.export_statistics"]))
        other = Group.objects.get(name="Ban quản lý người dùng")
        stats_only = self.make_admin("legacy-stats@example.com", groups=[old])
        mixed = self.make_admin("legacy-mixed@example.com", groups=[old, other],
                                codes=["moderation.verify_certificate"])
        migration = import_module("apps.accounts.migrations.0006_retire_statistics_group")
        migration.retire_statistics_group(apps, SimpleNamespace(connection=connection))
        self.assertFalse(self.fresh(stats_only).groups.exists())
        self.assertEqual(list(self.fresh(mixed).groups.all()), [other])
        self.assertEqual(rbac.user_direct_codes(self.fresh(mixed)), {"moderation.verify_certificate"})
        self.assertEqual(self.fresh(stats_only).status, "ACTIVE")
        self.assertFalse(self.fresh(stats_only).is_superuser)
        self.assertNotIn(old.name, seed_specialist_groups(reset=True))
        self.assertFalse(Group.objects.filter(name=old.name).exists())
        self.assertNotIn("dashboard.view_statistics", rbac.existing_managed_codes())
        self.assertNotIn("dashboard.export_statistics", rbac.existing_managed_codes())
