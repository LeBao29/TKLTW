import csv
import io
from unittest import mock

from django.apps import apps
from django.urls import reverse
from openpyxl import load_workbook

from apps.accounts.models import UserRole
from apps.dashboard import periods, reports, views

from .base import RANGE, DashboardTestCase, utc

Q = {"date_from": "2026-12-01", "date_to": "2026-12-04", "granularity": "day"}


class ExportBuildTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.mk_user("s1@example.com", created=utc(2026, 12, 2, 3))
        self.mk_user("e1@example.com", role=UserRole.EMPLOYER, created=utc(2026, 12, 3, 3))
        self.report = reports.build_users_report(periods.DateRange(RANGE.start, TODAY_END), "day")

    def test_csv_has_bom_period_and_matches_report(self):
        content, ctype, name = reports.export_report(self.report, "csv")
        self.assertTrue(content.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(ctype, "text/csv; charset=utf-8")
        self.assertEqual(name, "interndn-users-20261201_20261204.csv")
        rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
        self.assertEqual(rows[0], ["Thống kê người dùng"])
        self.assertIn(["Khoảng thời gian", "01/12/2026 – 04/12/2026", "Múi giờ", "Asia/Ho_Chi_Minh"], rows)
        self.assertIn(["Tài khoản đăng ký mới", "2"], rows)
        self.assertIn(["02/12/2026", "1", "0", "1"], rows)

    def test_xlsx_sheets_headers_and_values(self):
        content, ctype, name = reports.export_report(self.report, "xlsx")
        self.assertTrue(name.endswith(".xlsx"))
        wb = load_workbook(io.BytesIO(content))
        self.assertGreaterEqual(len(wb.sheetnames), 4)
        self.assertTrue(all(len(n) <= 31 and not any(c in n for c in "[]:*?/\\") for n in wb.sheetnames))
        self.assertEqual(len(set(wb.sheetnames)), len(wb.sheetnames))
        ws = wb[wb.sheetnames[0]]
        values = [[c.value for c in row] for row in ws.iter_rows()]
        self.assertIn(["Tài khoản đăng ký mới", 2], values)
        self.assertTrue(ws["A1"].font.bold)

    def test_formula_injection_is_neutralised_in_both_formats(self):
        evil = reports.Report("users", "=HYPERLINK(\"http://x\")", RANGE, "day", has_period_data=True,
                              tables=[reports.Table("t", "+cmd", ["@h"], [["=1+1", 5], ["-2+3", "ok"], ["\tTab", 1]])])
        csv_text = reports.export_csv(evil).decode("utf-8-sig")
        self.assertNotIn("\n=", csv_text)
        self.assertIn("'=1+1", csv_text)
        ws = load_workbook(io.BytesIO(reports.export_xlsx(evil))).worksheets[0]
        cells = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
        self.assertTrue(all(not v.startswith(("=", "+", "-", "@")) for v in cells), cells)
        self.assertEqual(ws.cell(row=ws.max_row, column=2).value, 1)  # số giữ nguyên là số

    def test_export_validation(self):
        with self.assertRaises(reports.ExportError):
            reports.export_report(self.report, "pdf")
        empty = reports.build_users_report(periods.DateRange(RANGE.start, RANGE.start), "day")
        empty.has_period_data = False
        with self.assertRaises(reports.ExportError) as ctx:
            reports.export_report(empty, "csv")
        self.assertIn("Không có dữ liệu", str(ctx.exception))
        with mock.patch.object(reports, "MAX_EXPORT_ROWS", 3), self.assertRaises(reports.ExportError):
            reports.export_report(self.report, "csv")

    def test_sheet_names_are_unique_even_for_long_or_odd_titles(self):
        tables = [reports.Table(f"t{i}", "Rất dài " * 10 + "[a]:b", ["h"], [[1]]) for i in range(3)]
        report = reports.Report("users", "T", RANGE, "day", tables=tables, has_period_data=True)
        wb = load_workbook(io.BytesIO(reports.export_xlsx(report)))
        self.assertEqual(len(set(wb.sheetnames)), 3)


TODAY_END = __import__("datetime").date(2026, 12, 4)


class ExportViewTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.stats_admin())
        self.mk_user("s1@example.com", created=utc(2026, 12, 2, 3))

    def url(self, report="users", fmt="csv"):
        return reverse("dashboard:export", args=[report, fmt])

    def test_download_headers_and_content_equal_page_data(self):
        resp = self.client.get(self.url(), Q)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(resp["Content-Disposition"], 'attachment; filename="interndn-users-20261201_20261204.csv"')
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", resp["Cache-Control"])
        page = self.client.get(reverse("dashboard:users"), Q)
        kpi = self.kpis(page.context["report"])
        self.assertIn(f"Tài khoản đăng ký mới,{kpi['Tài khoản đăng ký mới']}", resp.content.decode("utf-8-sig"))

    def test_xlsx_download(self):
        resp = self.client.get(self.url(fmt="xlsx"), Q)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml", resp["Content-Type"])
        self.assertTrue(load_workbook(io.BytesIO(resp.content)).sheetnames)

    def test_every_report_exports(self):
        self.make_ready_opportunity(status="PENDING")
        opp = apps.get_model("opportunities", "Opportunity").objects.get()
        self.set_fields(opp, created_at=utc(2026, 12, 2, 3))
        student = self.profile(self.make_user("sv@example.com"))
        apps.get_model("applications", "Application").objects.create(student=student, opportunity=opp, submitted_at=utc(2026, 12, 2, 3))
        for report in ("users", "opportunities", "applications"):
            for fmt in ("csv", "xlsx"):
                self.assertEqual(self.client.get(self.url(report, fmt), Q).status_code, 200, (report, fmt))

    def test_unknown_report_or_format_is_404(self):
        self.assertEqual(self.client.get(self.url("secrets", "csv"), Q).status_code, 404)
        self.assertEqual(self.client.get(self.url("users", "pdf"), Q).status_code, 404)

    def test_no_data_redirects_with_warning_and_no_file(self):
        resp = self.client.get(self.url(), {"date_from": "2026-01-01", "date_to": "2026-01-07"}, follow=True)
        self.assertContains(resp, "Không có dữ liệu trong khoảng thời gian đã chọn để xuất")
        self.assertNotIn("attachment", resp.get("Content-Disposition", ""))

    def test_invalid_filter_redirects_back_with_error(self):
        resp = self.client.get(self.url(), {"date_from": "2026-12-03", "date_to": "2026-12-01"}, follow=True)
        self.assertContains(resp, "ngày bắt đầu sau ngày kết thúc")

    def test_permissions(self):
        self.client.logout()
        self.assertIn(reverse("accounts:admin-login"), self.client.get(self.url(), Q).url)
        student, _p = self.make_student("sv9@example.com")
        self.login_as(student)
        self.assertEqual(self.client.get(self.url(), Q).status_code, 403)
        for i, codes in enumerate((["dashboard.view_statistics"], ["dashboard.export_statistics"], ["moderation.handle_report"], ["dashboard.view_statistics", "dashboard.export_statistics"])):
            self.login_as(self.make_admin(f"legacy-export-{i}@example.com", codes=codes))
            self.assertEqual(self.client.get(self.url(), Q).status_code, 403, codes)
        self.login_as(self.make_admin("boss@example.com", superuser=True))
        self.assertEqual(self.client.get(self.url(), Q).status_code, 200)

    def test_export_is_audited_with_actor_and_filters_but_no_data(self):
        self.client.get(self.url(), Q)
        row = apps.get_model("moderation", "AuditLog").objects.get(action="statistics_exported")
        self.assertEqual(row.actor_id, self.admin.pk)
        self.assertEqual((row.metadata["report"], row.metadata["format"], row.metadata["date_from"], row.metadata["date_to"]),
                         ("users", "csv", "2026-12-01", "2026-12-04"))
        self.assertNotIn("s1@example.com", str(row.metadata))

    def test_build_failure_is_reported_and_logged_not_leaked(self):
        with mock.patch.object(reports, "build_report", side_effect=RuntimeError("secret internals")):
            with self.assertLogs("apps.dashboard.views", level="ERROR"):
                resp = self.client.get(self.url(), Q, follow=True)
        self.assertContains(resp, "Không thể xuất báo cáo lúc này")
        self.assertNotContains(resp, "secret internals")
        self.assertTrue(apps.get_model("moderation", "AuditLog").objects.filter(action="statistics_export_failed").exists())

    def test_rate_limit(self):
        with mock.patch.object(views, "EXPORT_LIMIT_PER_HOUR", 2):
            for _ in range(2):
                self.assertEqual(self.client.get(self.url(), Q).status_code, 200)
            resp = self.client.get(self.url(), Q, follow=True)
        self.assertContains(resp, "xuất quá nhiều báo cáo")
