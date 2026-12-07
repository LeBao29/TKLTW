from datetime import date
from unittest import mock

from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.dashboard import reports

from .base import RANGE, DashboardTestCase, utc

STUDENT, EMPLOYER, ADMIN = UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN


class UserStatisticsTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.s1 = self.mk_user("s1@example.com", created=utc(2026, 11, 30, 17, 30), verified=utc(2026, 12, 2, 3))  # 01/12 00:30 VN
        self.s2 = self.mk_user("s2@example.com", status=UserStatus.PENDING, created=utc(2026, 12, 3, 3), last_login=utc(2026, 12, 5, 3))
        self.s3 = self.mk_user("s3@example.com", status=UserStatus.LOCKED, created=utc(2026, 11, 30, 16, 59, 59),  # 23:59:59 ngày 30/11 VN
                               verified=utc(2026, 12, 2, 5))
        self.e1 = self.mk_user("e1@example.com", role=EMPLOYER, created=utc(2026, 12, 7, 16, 59, 59), last_login=utc(2026, 12, 6, 3))
        self.e2 = self.mk_user("e2@example.com", role=EMPLOYER, created=utc(2026, 12, 7, 17, 0, 0))  # 00:00 ngày 08/12 VN
        self.admin = self.mk_user("ad@example.com", role=ADMIN, created=utc(2026, 12, 2, 3), verified=utc(2026, 12, 2, 3),
                                  last_login=utc(2026, 12, 2, 4))
        for _ in range(2):
            self.audit("account_locked", self.s1, utc(2026, 12, 3, 5))  # cùng một tài khoản bị khóa hai lần -> tính một
        self.audit("account_locked", self.e1, utc(2026, 12, 9, 5))  # ngoài kỳ
        self.audit("account_unlocked", self.s1, utc(2026, 12, 4, 5))  # không phải khóa

    def report(self, granularity="day"):
        return reports.build_users_report(RANGE, granularity)

    def test_kpis_respect_vietnam_day_boundaries_and_exclude_admins(self):
        kpi = self.kpis(self.report())
        self.assertEqual(kpi["Tài khoản đăng ký mới"], 3)  # s1, s2, e1
        self.assertEqual(kpi["Sinh viên đăng ký mới"], 2)
        self.assertEqual(kpi["Doanh nghiệp đăng ký mới"], 1)
        self.assertEqual(kpi["Tài khoản được xác thực trong kỳ"], 2)  # s1 và s3; admin không tính
        self.assertEqual(kpi["Người dùng có đăng nhập lần cuối trong kỳ (không trùng)"], 2)
        self.assertEqual(kpi["Tài khoản bị khóa trong kỳ (không trùng)"], 1)

    def test_snapshot_matrix_is_current_state_not_period(self):
        rows = {r[0]: r[1:] for r in self.table(self.report(), "accounts_now").rows}
        self.assertEqual(rows["Sinh viên"], [1, 1, 1, 3])  # chờ xác thực, hoạt động, bị khóa, tổng
        self.assertEqual(rows["Doanh nghiệp"], [0, 2, 0, 2])
        self.assertEqual(rows["Quản trị viên"], [0, 1, 0, 1])

    def test_daily_series_is_continuous_and_zero_filled(self):
        rows = self.table(self.report(), "registrations").rows
        self.assertEqual(len(rows), 7)
        by_label = {r[0]: r[1:] for r in rows}
        self.assertEqual(by_label["01/12/2026"], [1, 0, 1])  # 00:30 VN, không bị tính vào 30/11
        self.assertEqual(by_label["03/12/2026"], [1, 0, 1])
        self.assertEqual(by_label["07/12/2026"], [0, 1, 1])
        self.assertEqual(by_label["02/12/2026"], [0, 0, 0])
        self.assertEqual(sum(r[3] for r in rows), 3)

    def test_week_and_month_series_add_up(self):
        weeks = self.table(self.report("week"), "registrations").rows
        self.assertEqual([(r[0], r[1], r[2]) for r in weeks], [("Tuần từ 30/11/2026", 2, 0), ("Tuần từ 07/12/2026", 0, 1)])
        months = self.table(self.report("month"), "registrations").rows
        self.assertEqual(months, [["Tháng 12/2026", 2, 1, 3]])  # s3 (30/11) nằm ngoài khoảng nên không bị đếm

    def test_student_year_and_company_status_tables(self):
        self.profile(self.s1, year=2)
        self.profile(self.s2, year=None)
        self.profile(self.s3, year=2)
        self.company_profile(self.e1, "VERIFIED", tax="0123456781")
        self.company_profile(self.e2, "PENDING", tax="0123456782")
        report = self.report()
        self.assertEqual(self.table(report, "students_by_year").rows, [["Năm 2", 2], ["Chưa khai báo", 1]])
        self.assertEqual(self.table(report, "companies_by_status").rows,
                         [["Chờ xác thực", 1], ["Đã xác thực", 1], ["Bị từ chối", 0]])

    def test_no_personal_data_in_output(self):
        report = self.report()
        cells = [str(c) for t in report.tables for row in t.rows for c in row]
        self.assertFalse([c for c in cells if "@" in c or "example.com" in c])

    def test_empty_period_has_no_data_but_snapshot_remains(self):
        report = reports.build_users_report(__import__("apps.dashboard.periods", fromlist=["x"]).DateRange(date(2026, 1, 1), date(2026, 1, 7)), "day")
        self.assertFalse(report.has_period_data)
        self.assertEqual(sum(self.table(report, "accounts_now").rows[0][1:4]), 3)

    def test_audit_section_is_skipped_when_moderation_missing(self):
        real = reports.optional_model
        with mock.patch.object(reports, "optional_model", side_effect=lambda a, n: None if a == "moderation" else real(a, n)):
            kpi = self.kpis(self.report())
        self.assertNotIn("Tài khoản bị khóa trong kỳ (không trùng)", kpi)


class UserStatisticsPageTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.login_as(self.stats_admin())
        self.mk_user("s1@example.com", created=utc(2026, 12, 2, 3))

    def test_page_renders_with_defaults_and_shows_export_links(self):
        resp = self.client.get(reverse("dashboard:users"))
        self.assertContains(resp, "Tổng quan trong kỳ")
        self.assertContains(resp, "05/11/2026 – 04/12/2026")
        self.assertContains(resp, "date_from=2026-11-05&amp;date_to=2026-12-04")
        self.assertContains(resp, reverse("dashboard:export", args=["users", "csv"]))

    def test_filter_applied_and_empty_state(self):
        url = reverse("dashboard:users")
        resp = self.client.get(url, {"date_from": "2026-11-30", "date_to": "2026-12-04", "granularity": "week"})
        self.assertContains(resp, "Tuần từ 30/11/2026")
        resp = self.client.get(url, {"date_from": "2026-01-01", "date_to": "2026-01-07"})
        self.assertContains(resp, "Không có dữ liệu phát sinh")

    def test_invalid_filter_shows_error_and_no_report(self):
        resp = self.client.get(reverse("dashboard:users"), {"date_from": "2026-12-03", "date_to": "2026-12-01"})
        self.assertContains(resp, "ngày bắt đầu sau ngày kết thúc")
        self.assertIsNone(resp.context["report"])

    def test_query_failure_is_reported_and_logged(self):
        with mock.patch.object(reports, "build_report", side_effect=RuntimeError("db down")):
            with self.assertLogs("apps.dashboard.views", level="ERROR"):
                resp = self.client.get(reverse("dashboard:users"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Không thể tổng hợp số liệu")

    def test_export_links_hidden_without_export_permission(self):
        self.login_as(self.stats_admin("xem@example.com", codes=["dashboard.view_statistics"]))
        resp = self.client.get(reverse("dashboard:users"))
        self.assertNotContains(resp, "/statistics/export/")
