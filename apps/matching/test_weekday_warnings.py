from django.test import SimpleTestCase
from apps.matching.engine import schedule_fit


class WeekdayWarningTests(SimpleTestCase):
    def test_repeated_conflicts_are_grouped_by_actual_weekday(self):
        def slot(day, **extra):
            return dict(weekday=day, start_time=480, end_time=600,
                        valid_from="2026-01-01", valid_to="2026-12-31", **extra)
        rows = [slot(0, kind="FREE")]
        job = dict(start_date="2026-01-05", end_date="2026-01-18",
                   hours_per_week=6, shifts=[slot(0), slot(2, mandatory=True)])
        preference = dict(available_from="2026-01-01", available_to="2026-12-31",
                          max_hours_per_week=20)
        score, eligible, reasons, weeks = schedule_fit(rows, preference, job)
        self.assertFalse(eligible)
        self.assertAlmostEqual(score, 100/3)
        self.assertEqual(len(weeks), 2)
        self.assertIn("Xung đột ca bắt buộc: Thứ 4.", reasons)
        self.assertIn("Ca tiếp nhận chưa khớp lịch rảnh: Thứ 4.", reasons)
        self.assertEqual(len(reasons), len(set(reasons)))
        self.assertFalse(any("2026-" in reason for reason in reasons))
        self.assertIn("Tổng số giờ ca tiếp nhận trong tuần không đủ yêu cầu.", reasons)

    def test_weekly_shortage_does_not_invent_conflicting_weekday(self):
        slot = dict(weekday=0, start_time=480, end_time=600,
                    valid_from="2026-01-01", valid_to="2026-12-31")
        job = dict(start_date="2026-01-05", end_date="2026-01-11",
                   hours_per_week=4, shifts=[slot])
        preference = dict(available_from="2026-01-01", available_to="2026-12-31",
                          max_hours_per_week=20)
        _, _, reasons, _ = schedule_fit([dict(slot, kind="FREE")], preference, job)
        self.assertFalse(any("Thứ 2" in reason for reason in reasons))
