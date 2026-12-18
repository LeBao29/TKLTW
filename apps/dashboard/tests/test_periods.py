from datetime import date

from apps.accounts.models import User, UserRole
from apps.dashboard import periods
from apps.dashboard.forms import StatsFilterForm

from .base import RANGE, TODAY, DashboardTestCase, utc


class DateRangeTests(DashboardTestCase):
    def test_range_is_inclusive_of_last_day_in_vietnam_time(self):
        self.assertEqual(RANGE.days, 7)
        self.assertEqual(RANGE.start_dt.isoformat(), "2026-12-01T00:00:00+07:00")
        self.assertEqual(RANGE.end_dt.isoformat(), "2026-12-08T00:00:00+07:00")
        self.assertEqual(RANGE.label(), "01/12/2026 – 07/12/2026")

    def test_utc_boundaries_map_to_vietnam_days(self):
        cases = {
            utc(2026, 11, 30, 16, 59, 59): False,  # 23:59:59 ngày 30/11 giờ VN
            utc(2026, 11, 30, 17, 0, 0): True,  # 00:00 ngày 01/12 giờ VN
            utc(2026, 12, 7, 16, 59, 59): True,  # 23:59:59 ngày 07/12 giờ VN
            utc(2026, 12, 7, 17, 0, 0): False,  # 00:00 ngày 08/12 giờ VN
        }
        for i, (moment, inside) in enumerate(cases.items()):
            self.mk_user(f"u{i}@example.com", created=moment)
        got = set(User.objects.filter(**RANGE.within("created_at")).values_list("created_at", flat=True))
        self.assertEqual({m for m, inside in cases.items() if inside}, {g.astimezone(utc(2026, 1, 1).tzinfo) for g in got})

    def test_db_bucket_uses_vietnam_day_not_utc(self):
        self.mk_user("a@example.com", created=utc(2026, 11, 30, 17, 30))  # = 01/12 00:30 giờ VN
        rows = list(User.objects.annotate(b=periods.bucket_expr("created_at", "day")).values_list("b", flat=True))
        self.assertEqual([periods.normalize_bucket(r, "day") for r in rows], [date(2026, 12, 1)])

    def test_bucket_starts_labels_and_week_starts_monday(self):
        self.assertEqual(len(periods.bucket_starts(RANGE, "day")), 7)
        weeks = periods.bucket_starts(RANGE, "week")
        self.assertEqual(weeks, [date(2026, 11, 30), date(2026, 12, 7)])
        self.assertTrue(all(w.weekday() == 0 for w in weeks))
        self.assertEqual(periods.bucket_starts(periods.DateRange(date(2026, 10, 15), date(2027, 1, 2)), "month"),
                         [date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)])
        self.assertEqual(periods.bucket_label(date(2026, 12, 1), "day"), "01/12/2026")
        self.assertEqual(periods.bucket_label(date(2026, 11, 30), "week"), "Tuần từ 30/11/2026")
        self.assertEqual(periods.bucket_label(date(2026, 12, 1), "month"), "Tháng 12/2026")

    def test_auto_granularity(self):
        self.assertEqual(periods.auto_granularity(RANGE), "day")
        self.assertEqual(periods.auto_granularity(periods.DateRange(date(2026, 6, 1), date(2026, 12, 1))), "week")
        self.assertEqual(periods.auto_granularity(periods.DateRange(date(2025, 6, 1), date(2026, 12, 1))), "month")


class FilterFormTests(DashboardTestCase):
    def form(self, **data):
        form = StatsFilterForm(data)
        form.is_valid()
        return form

    def test_defaults_to_last_30_days(self):
        form = self.form()
        rng = form.cleaned_data["range"]
        self.assertEqual((rng.start, rng.end, rng.days), (date(2026, 11, 5), TODAY, 30))
        self.assertEqual(form.cleaned_data["granularity"], "day")

    def test_partial_input_is_completed(self):
        only_from = self.form(date_from="2026-12-01").cleaned_data["range"]
        self.assertEqual((only_from.start, only_from.end), (date(2026, 12, 1), TODAY))
        only_to = self.form(date_to="2026-12-02").cleaned_data["range"]
        self.assertEqual((only_to.start, only_to.end), (date(2026, 11, 3), date(2026, 12, 2)))

    def test_invalid_inputs(self):
        cases = {
            "đảo ngược": dict(date_from="2026-12-03", date_to="2026-12-01"),
            "tương lai": dict(date_from="2026-12-01", date_to="2026-12-05"),
            "quá dài": dict(date_from="2024-01-01", date_to="2026-12-01"),
            "ngày sai": dict(date_from="không-phải-ngày"),
            "nhóm sai": dict(granularity="hour"),
            "ngày dài theo ngày": dict(date_from="2025-06-01", date_to="2026-12-01", granularity="day"),
        }
        for label, data in cases.items():
            self.assertFalse(StatsFilterForm(data).is_valid(), label)

    def test_limits_are_inclusive(self):
        ok = self.form(date_from="2025-12-04", date_to="2026-12-04", granularity="day")  # đúng 366 ngày
        self.assertTrue(ok.is_valid(), ok.errors)
        two_years = self.form(date_from="2024-12-03", date_to="2026-12-02")  # 731 ngày
        self.assertTrue(two_years.is_valid(), two_years.errors)
        self.assertEqual(two_years.cleaned_data["granularity"], "month")
