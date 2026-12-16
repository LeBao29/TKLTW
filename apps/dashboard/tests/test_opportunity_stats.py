from datetime import timedelta
from unittest import mock

from django.apps import apps
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.dashboard import reports
from apps.moderation import opportunity_services as svc

from .base import RANGE, TODAY, DashboardTestCase, utc

MODERATE, REVIEW = "moderation.moderate_content", "moderation.review_opportunity"


class OpportunityStatisticsTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        far = TODAY + timedelta(days=30)
        dates = {"start_date": TODAY, "end_date": TODAY + timedelta(days=60)}
        self.a = self.set_fields(self.make_ready_opportunity(status="PUBLISHED", mode="HYBRID", deadline=far, **dates),
                                 created_at=utc(2026, 11, 30, 17, 30), published_at=utc(2026, 12, 2, 3))  # tạo 01/12 00:30 VN
        self.b = self.set_fields(self.make_ready_opportunity(status="PENDING", mode="HYBRID", deadline=far, **dates), created_at=utc(2026, 12, 3, 3))
        self.c = self.set_fields(self.make_ready_opportunity(status="REMOVED", mode="REMOTE", deadline=far, **dates),
                                 created_at=utc(2026, 12, 5, 3), published_at=utc(2026, 12, 6, 3))
        self.old = self.set_fields(self.make_ready_opportunity(status="PUBLISHED", mode="ONSITE", deadline=far, **dates),
                                   created_at=utc(2026, 11, 30, 16, 59, 59), published_at=utc(2026, 11, 20))  # ngoài kỳ
        self.expired = self.set_fields(self.make_ready_opportunity(status="PUBLISHED", deadline=TODAY - timedelta(days=1), **dates),
                                       created_at=utc(2026, 10, 1))

    def report(self, granularity="day"):
        return reports.build_opportunities_report(RANGE, granularity)

    def test_kpis(self):
        kpi = self.kpis(self.report())
        self.assertEqual(kpi["Tin tạo mới trong kỳ"], 3)
        self.assertEqual(kpi["Tin được duyệt công khai trong kỳ"], 2)
        self.assertEqual(kpi["Doanh nghiệp có tin mới trong kỳ (không trùng)"], 3)
        self.assertEqual(kpi["Tin đang chờ duyệt hiện tại"], 1)
        # công khai = PUBLISHED, còn hạn, doanh nghiệp VERIFIED, tài khoản ACTIVE: a và old; expired hết hạn nên không tính
        self.assertEqual(kpi["Tin đang công khai hiện tại (còn hạn, doanh nghiệp đã xác thực)"], 2)

    def test_public_count_matches_rule_when_company_or_account_changes(self):
        self.a.company.status = "PENDING"
        self.a.company.save(update_fields=["status"])
        self.assertEqual(self.kpis(self.report())["Tin đang công khai hiện tại (còn hạn, doanh nghiệp đã xác thực)"], 1)

    def test_distinct_companies(self):
        self.set_fields(self.b, company=self.a.company)  # hai tin của cùng một doanh nghiệp
        self.assertEqual(self.kpis(self.report())["Doanh nghiệp có tin mới trong kỳ (không trùng)"], 2)

    def test_status_and_mode_tables_only_count_created_in_range(self):
        report = self.report()
        status = dict(self.table(report, "by_status").rows)
        self.assertEqual((status["Đang đăng"], status["Chờ duyệt"], status["Đã gỡ"], status["Đã đóng"]), (1, 1, 1, 0))
        self.assertEqual(sum(status.values()), 3)
        self.assertEqual(dict(self.table(report, "by_mode").rows), {"HYBRID": 2, "REMOTE": 1})

    def test_expired_status_in_period_matches_public_count(self):
        self.set_fields(self.a, deadline=TODAY - timedelta(days=1))
        status = dict(self.table(self.report(), "by_status").rows)
        self.assertEqual(status["Hết hạn"], 1)
        self.assertEqual(status["Đang đăng"], 0)
        self.assertEqual(self.kpis(self.report())["Tin đang công khai hiện tại (còn hạn, doanh nghiệp đã xác thực)"], 1)

    def test_series_counts_created_and_published_separately(self):
        rows = {r[0]: r[1:] for r in self.table(self.report(), "series").rows}
        self.assertEqual(rows["01/12/2026"], [1, 0])
        self.assertEqual(rows["02/12/2026"], [0, 1])
        self.assertEqual(rows["03/12/2026"], [1, 0])
        self.assertEqual(rows["05/12/2026"], [1, 0])
        self.assertEqual(rows["06/12/2026"], [0, 1])
        self.assertEqual(len(rows), 7)
        self.assertEqual(self.table(self.report("month"), "series").rows, [["Tháng 12/2026", 3, 2]])

    def test_moderation_outcomes_in_period(self):
        admin = self.make_admin(codes=[REVIEW, MODERATE])
        recorded_at = utc(2026, 12, 4, 3)
        record_model = apps.get_model("moderation", "ModerationRecord")
        real_create = record_model.objects.create

        def create_at_fixed_time(*args, **kwargs):
            kwargs.setdefault("created_at", recorded_at)
            return real_create(*args, **kwargs)

        # Field.default retains the original timezone.now callable. Inject the
        # timestamp at INSERT, without modifying append-only records afterwards.
        with mock.patch("apps.moderation.opportunity_services.timezone.localdate", return_value=TODAY), \
             mock.patch("apps.moderation.opportunity_services.timezone.now", return_value=recorded_at), \
             mock.patch.object(record_model.objects, "create", side_effect=create_at_fixed_time):
            svc.review_opportunity(actor=admin, opportunity_id=self.b.pk, decision="PUBLISHED")
            svc.check_content(actor=admin, opportunity_id=self.a.pk, outcome="WARN", reason="Nội dung cần chỉnh sửa lại")
        records = record_model.objects.filter(opportunity_id__in=[self.a.pk, self.b.pk])
        self.assertCountEqual(list(records.values_list("created_at", flat=True)), [recorded_at, recorded_at])
        today = reports.periods.DateRange(TODAY, TODAY)
        report = reports.build_opportunities_report(today, "day")
        self.assertEqual(dict(self.table(report, "moderation").rows), {
            "Đã duyệt": 1, "Từ chối": 0, "Không vi phạm": 0, "Cảnh cáo": 1, "Đã gỡ": 0})

    def test_empty_period(self):
        report = reports.build_opportunities_report(reports.periods.DateRange(TODAY - timedelta(days=400), TODAY - timedelta(days=394)), "day")
        self.assertFalse(report.has_period_data)


class ApplicationStatisticsTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.Application = apps.get_model("applications", "Application")
        self.History = apps.get_model("applications", "ApplicationHistory")
        self.opp1 = self.make_ready_opportunity(status="PUBLISHED")
        self.opp2 = self.make_ready_opportunity(status="PUBLISHED")
        self.students = [self.profile(self.make_user(f"sv{i}@example.com"), f"SV {i}") for i in range(5)]

    def apply(self, student, opp, status, when):
        app = self.Application.objects.create(student=student, opportunity=opp, status=status, submitted_at=when)
        return app

    def build(self):
        return reports.build_applications_report(RANGE, "day")

    def seed(self):
        s = self.students
        a1 = self.apply(s[0], self.opp1, "OFFERED", utc(2026, 11, 30, 17, 30))  # 01/12 00:30 VN
        a2 = self.apply(s[1], self.opp1, "WITHDRAWN", utc(2026, 12, 3, 3))  # từng nhận đề nghị rồi rút
        a3 = self.apply(s[2], self.opp2, "INTERVIEW", utc(2026, 12, 4, 3))
        a4 = self.apply(s[0], self.opp2, "REJECTED", utc(2026, 12, 5, 3))  # cùng sinh viên s0, tin khác
        self.apply(s[3], self.opp1, "SUBMITTED", utc(2026, 11, 30, 16, 59, 59))  # ngoài kỳ (23:59:59 ngày 30/11 VN)
        for app, steps in ((a1, ["REVIEWING", "INTERVIEW", "OFFERED"]), (a2, ["REVIEWING", "INTERVIEW", "OFFERED", "WITHDRAWN"]),
                           (a3, ["REVIEWING", "INTERVIEW"]), (a4, ["REVIEWING", "REJECTED"])):
            for step in steps:
                self.History.objects.create(application=app, to_status=step, actor=app.opportunity.company.user)

    def test_kpis_use_distinct_counts_and_history(self):
        self.seed()
        kpi = self.kpis(self.build())
        self.assertEqual(kpi["Hồ sơ nộp trong kỳ"], 4)
        self.assertEqual(kpi["Sinh viên ứng tuyển (không trùng)"], 3)
        self.assertEqual(kpi["Tin có hồ sơ (không trùng)"], 2)
        self.assertEqual(kpi["Hồ sơ từng được mời phỏng vấn"], 3)  # a1, a2, a3
        self.assertEqual(kpi["Hồ sơ từng nhận đề nghị"], 2)  # a1 và a2 (dù a2 sau đó rút)
        self.assertEqual(kpi["Tỷ lệ nhận đề nghị"], "50.0%")

    def test_without_history_falls_back_to_current_status(self):
        self.seed()
        real = reports.optional_model
        with mock.patch.object(reports, "optional_model", side_effect=lambda a, n: None if n == "ApplicationHistory" else real(a, n)):
            report = self.build()
        kpi = self.kpis(report)
        self.assertEqual(kpi["Hồ sơ từng nhận đề nghị"], 1)  # chỉ a1 còn ở OFFERED
        self.assertIn("trạng thái hiện tại", self.table(report, "overview").note)

    def test_status_table_and_series(self):
        self.seed()
        report = self.build()
        status = dict(self.table(report, "by_status").rows)
        self.assertEqual((status["Đã nhận đề nghị"], status["Đã rút"], status["Phỏng vấn"], status["Bị từ chối"], status["Đã nộp"]), (1, 1, 1, 1, 0))
        rows = {r[0]: r[1] for r in self.table(report, "series").rows}
        self.assertEqual((rows["01/12/2026"], rows["03/12/2026"], rows["04/12/2026"], rows["05/12/2026"]), (1, 1, 1, 1))
        self.assertEqual(sum(rows.values()), 4)

    def test_unknown_status_goes_to_other_and_empty_rate_is_dash(self):
        # Unknown status cannot be persisted under the approved CHECK.
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.apply(self.students[0], self.opp1, "SOMETHING_NEW", utc(2026, 12, 2, 3))
        # Exercise forward-compatible reporting separately, without invalid rows.
        from django.db.models.query import QuerySet
        self.apply(self.students[0], self.opp1, "SUBMITTED", utc(2026, 12, 2, 3))
        original = QuerySet.annotate
        def with_unknown(qs, *args, **kwargs):
            if qs.model is self.Application and qs._fields == ("status",):
                return [("SOMETHING_NEW", 1)]
            return original(qs, *args, **kwargs)
        with mock.patch.object(QuerySet, "annotate", with_unknown):
            status = dict(self.table(self.build(), "by_status").rows)
        self.assertEqual(status["Khác"], 1)
        empty = reports.build_applications_report(reports.periods.DateRange(TODAY - timedelta(days=100), TODAY - timedelta(days=90)), "day")
        self.assertEqual(self.kpis(empty)["Tỷ lệ nhận đề nghị"], "—")
        self.assertFalse(empty.has_period_data)

    def test_module_not_installed(self):
        real = reports.optional_model
        with mock.patch.object(reports, "optional_model", side_effect=lambda a, n: None if a == "applications" else real(a, n)):
            report = self.build()
        self.assertFalse(report.has_period_data)
        self.assertIn("chưa khả dụng", report.tables[0].rows[0][0])


class OpportunityPagesTests(DashboardTestCase):
    def test_pages_render_for_all_three_reports(self):
        self.login_as(self.stats_admin())
        self.make_ready_opportunity(status="PENDING")
        for name in ("opportunities", "applications"):
            self.assertEqual(self.client.get(reverse(f"dashboard:{name}")).status_code, 200, name)
        self.assertContains(self.client.get(reverse("dashboard:opportunities")), "Tin tạo mới trong kỳ")
