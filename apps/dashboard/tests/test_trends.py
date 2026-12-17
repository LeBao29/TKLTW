from django.urls import reverse

from apps.applications.models import Application, ApplicationHistory
from apps.dashboard import periods, reports
from apps.moderation.models import Report

from .base import DashboardTestCase, TODAY, utc


class TrendsTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("dashboard:trends")
        self.rng = periods.DateRange(TODAY.replace(day=1), TODAY)
        self.student = self.profile(self.make_user("trend-student@example.com"))
        self.opp = self.make_ready_opportunity(status="PUBLISHED")
        self.opp2 = self.make_ready_opportunity(status="PUBLISHED")

    def seed(self):
        # Same student applies twice on 01/12 in VN; an earlier application is outside.
        one = Application.objects.create(student=self.student, opportunity=self.opp,
            status="WITHDRAWN", submitted_at=utc(2026, 11, 30, 17, 0))
        two = Application.objects.create(student=self.student, opportunity=self.opp2,
            status="ACCEPTED", submitted_at=utc(2026, 12, 1, 3))
        Application.objects.create(student=self.student, opportunity=self.opp,
            status="REJECTED", submitted_at=utc(2026, 11, 30, 16, 59))
        for app in (one, two):
            ApplicationHistory.objects.create(application=app, to_status="ACCEPTED",
                actor=app.opportunity.company.user, created_at=utc(2026, 12, 2, 3))
        for status, when in [("OPEN", utc(2026, 12, 3)), ("REJECTED", utc(2026, 12, 3)),
                             ("OPEN", utc(2026, 12, 4, 17))]:
            Report.objects.create(reporter=self.student.user, target_opportunity=self.opp,
                title="Vi phạm", reason="Test", status=status, created_at=when)

    def test_daily_and_monthly_counts_distinct_and_vietnam_time(self):
        self.seed()
        report = reports.build_trends_report(self.rng, "day")
        self.assertEqual(report.tables[1].rows, [
            ["01/12/2026", 1, 0, 0], ["02/12/2026", 0, 1, 0],
            ["03/12/2026", 0, 0, 2], ["04/12/2026", 0, 0, 0],
        ])
        self.assertEqual([row[1] for row in report.tables[0].rows], [1, 1, 2])
        annual = reports.build_trends_report(periods.DateRange(TODAY.replace(month=1, day=1), TODAY), "month")
        self.assertEqual(len(annual.tables[1].rows), 12)
        self.assertEqual(annual.tables[1].rows[-1], ["Tháng 12/2026", 1, 1, 2])
        self.assertEqual(annual.tables[1].rows[-2], ["Tháng 11/2026", 1, 0, 0])

    def test_empty_default_and_year_preset(self):
        self.login_as(self.stats_admin())
        response = self.client.get(self.url)
        self.assertContains(response, 'id="trend-canvas"')
        self.assertContains(response, 'id="trend-data"')
        self.assertContains(response, "Tháng này")
        self.assertContains(response, "Năm nay")
        self.assertEqual(response.context["report"].period, self.rng)
        self.assertFalse(response.context["report"].has_period_data)
        annual = self.client.get(self.url + "?" + response.context["year_query"])
        self.assertEqual(annual.context["report"].granularity, "month")
        self.assertEqual(len(annual.context["trend_data"]["rows"]), 12)
        self.assertContains(annual, "Không có dữ liệu phát sinh")

    def test_permissions_and_invalid_range(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.login_as(self.student.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.login_as(self.make_admin("limited@example.com"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.login_as(self.stats_admin())
        response = self.client.get(self.url, {"date_from": "2026-12-04", "date_to": "2026-12-01"})
        self.assertContains(response, "Khoảng thời gian không hợp lệ")
        self.assertNotContains(response, 'id="trend-canvas"')

    def test_export_same_series(self):
        self.seed()
        self.login_as(self.stats_admin())
        response = self.client.get(reverse("dashboard:export", args=["trends", "csv"]),
            {"date_from": "2026-12-01", "date_to": "2026-12-04", "granularity": "day"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("03/12/2026,0,0,2", response.content.decode("utf-8-sig"))
