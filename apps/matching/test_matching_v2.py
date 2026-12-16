from datetime import date
from unittest import TestCase

from apps.matching.engine import calculate_match, recommend_opportunities
from apps.matching.scoring import combine, location_matches
from apps.schedules.application_fit import evaluate_application


class MatchingV2Tests(TestCase):
    def setUp(self):
        self.first = "2026-12-21"
        self.last = "2026-12-27"
        self.today = date.fromisoformat(self.first)
        self.pref = dict(available_from=self.first, available_to=self.last, max_hours_per_week=8)
        self.profile = dict(levels={1: 5}, preferences=[
            dict(position=1, mode="ONSITE", location="Hải Châu"),
        ])
        self.job = dict(id=1, position=1, mode="ONSITE", location="Hải Châu, Đà Nẵng",
                        requirements=[(1, 5, True)], shifts=[self.slot(0, mandatory=True), self.slot(1, mandatory=False)],
                        hours_per_week=4, start_date=self.first, end_date=self.last,
                        deadline=self.first, status="PUBLISHED", published_at=self.first)
        self.rows = []

    def slot(self, day, **kwargs):
        return dict(weekday=day, start_time=480, end_time=720,
                    valid_from=self.first, valid_to=self.last, **kwargs)

    def match(self):
        return calculate_match(self.profile, self.rows, self.pref, self.job, self.today)

    def test_legacy_friday_dates_do_not_cancel_saturdays(self):
        shift = dict(self.slot(5), valid_from="2026-12-18", valid_to="2026-12-18", end_time=960)
        self.job.update(start_date="2026-01-01", end_date="2027-01-01", hours_per_week=48, shifts=[shift])
        self.pref = None
        result = self.match()
        self.assertFalse(result["employer_schedule_missing"])
        self.assertEqual(result["matched_hours"], 52 * 8)
        self.assertIsNone(result["provisional_score"])
        self.assertEqual(result["schedule_score"], 100)
        self.assertAlmostEqual(result["duration_score"], 16.6, places=1)

    def test_weekly_36_of_48_without_student_limits(self):
        self.pref = None
        self.job.update(hours_per_week=48, end_date="2027-01-03", shifts=[
            dict(weekday=d, start_time=480, end_time=960, mandatory=False) for d in range(6)])
        self.rows = [dict(self.slot(d, kind=kind), end_time=end, valid_to="2027-01-03")
                     for d, kind, end in [(0, "STUDY", 960), (1, "BUSY", 720)]]
        result = self.match()
        self.assertEqual(result["schedule_score"], 75)
        self.assertEqual(result["matched_hours"], 72)
        self.assertEqual(result["required_hours"], 96)
        self.rows.clear()
        self.assertEqual(self.match()["schedule_score"], 100)

    def test_job_boundary_controls_shift_occurrence(self):
        self.job.update(shifts=[self.slot(5)], end_date="2026-12-25")
        self.assertTrue(self.match()["employer_schedule_missing"])
        self.job["end_date"] = "2026-12-26"
        self.assertEqual(self.match()["total_score"], 100)
        self.rows = [self.slot(5, kind="BUSY")]
        self.assertEqual(self.match()["total_score"], 0)

    def test_estimate_does_not_replace_full_score_or_enable_recommendations(self):
        self.assertIsNone(self.match()["provisional_score"])
        self.job["shifts"] = []
        self.profile["preferences"] = [{"mode": "REMOTE"}]
        result = self.match()
        self.assertEqual(result["provisional_score"], 66.7)
        self.assertIsNone(result["total_score"])
        self.assertFalse(result["eligible"])
        self.assertFalse(recommend_opportunities(self.profile, [], self.pref, [self.job], {}, self.today))
        self.profile["levels"] = {}
        self.assertIsNone(self.match()["provisional_score"])
        self.job.update(shifts=[], requirements=[])
        self.assertEqual(self.match()["provisional_score"], 0)
        self.profile["preferences"] = []
        self.assertIsNone(self.match()["provisional_score"])

    def test_weekly_capacity_does_not_double_count_shifts(self):
        from apps.schedules.comparison import weekly_capacity
        first, last = date(2026, 12, 21), date(2026, 12, 27)
        shifts = [dict(weekday=0, start_time=480, end_time=960),
                  dict(weekday=0, start_time=600, end_time=900)]
        self.assertEqual(weekly_capacity(shifts, first, last), 480)
        self.assertEqual(weekly_capacity(shifts, date(2026, 12, 22), last), 0)
        shifts += [dict(weekday=d, start_time=480, end_time=960) for d in range(1, 6)]
        self.assertEqual(weekly_capacity(shifts, first, last), 48*60)

    def test_exact_and_district(self):
        self.assertEqual(self.match()["total_score"], 100)
        self.assertTrue(location_matches("Q. Hai Chau", "Quận Hải Châu, Đà Nẵng"))
        self.assertFalse(location_matches("Hải Châu", "Hải Châu Bắc, Đà Nẵng"))
        self.assertFalse(location_matches("Sơn Trà, Đà Nẵng", "Hải Châu, Đà Nẵng"))

    def test_optional_cannot_replace_mandatory(self):
        self.rows = [self.slot(0, kind="STUDY")]
        result = self.match()
        self.assertFalse(result["eligible"])
        self.assertEqual(result["total_score"], 49)
        self.assertEqual(result["schedule_score"], 0)

    def test_no_overlap(self):
        self.rows = [self.slot(0, kind="STUDY"), self.slot(1, kind="BUSY")]
        self.assertEqual(self.match()["total_score"], 0)

    def test_study_conflict(self):
        self.rows.append(dict(self.slot(0, kind="STUDY"), end_time=600))
        result = self.match()
        self.assertEqual(result["schedule_score"], 0)
        self.assertEqual(result["total_score"], 49)

    def test_required_skill_excluded_from_recommendations(self):
        self.profile["levels"] = {1: 4}
        result = self.match()
        self.assertEqual(result["total_score"], 69)
        self.assertTrue(result["schedule_compatible"])
        self.assertFalse(result["eligible"])
        self.assertFalse(recommend_opportunities(self.profile, self.rows, self.pref, [self.job], {}, self.today))

    def test_incomplete_and_zero_are_distinct(self):
        self.assertEqual(self.match()["total_score"], 100)
        self.assertEqual(calculate_match(self.profile, [], None, self.job, self.today)["total_score"], 100)
        self.profile["preferences"] = []
        self.assertIsNone(self.match()["total_score"])

    def test_undeclared_criteria(self):
        self.profile["preferences"] = [{"mode": "ONSITE"}]
        self.assertEqual(self.match()["preference_score"], 30)
        self.assertEqual(self.match()["total_score"], 86)

    def test_no_required_skills_reweights(self):
        self.job["requirements"] = []
        self.profile["levels"] = {}
        self.profile["preferences"] = [{"mode": "ONSITE"}]
        self.assertIsNone(self.match()["skill_score"])
        self.assertEqual(self.match()["total_score"], 76.7)

    def test_limits_and_bands(self):
        for ratio, expected in [(0, 0), (49, 49), (50, 69), (79, 69), (80, 92), (100, 100)]:
            self.assertEqual(combine(100, ratio, 100, ratio == 100)["total_score"], expected)
        for skill, expected in [(0, "MEDIUM"), (50, "HIGH"), (75, "VERY_HIGH")]:
            self.assertEqual(combine(skill, 100, 100, True)["status"], expected)

    def test_comparison_uses_same_weekly_target(self):
        report = evaluate_application(self.rows, self.job["shifts"], self.pref, hours_per_week=4)
        self.assertEqual(report["score"], self.match()["schedule_score"])
        self.assertEqual(report["required_hours"], 4)
        self.assertTrue(report["eligible"])

    def test_outside_dates_and_max_hours_are_advisory_only(self):
        self.pref["available_to"] = "2026-12-20"
        self.assertEqual(self.match()["total_score"], 100)
        self.assertTrue(self.match()["goal_warnings"])
        self.pref.update(available_to=self.last, max_hours_per_week=2)
        self.assertEqual(self.match()["total_score"], 100)
        self.assertTrue(self.match()["schedule_compatible"])
        self.assertTrue(self.match()["goal_warnings"])

    def test_skipped(self):
        self.assertFalse(recommend_opportunities(self.profile, self.rows, self.pref, [self.job], {1: "SKIPPED"}, self.today))


    def test_old_free_rows_do_not_restrict_or_override(self):
        self.rows = [self.slot(6, kind="FREE")]
        self.assertEqual(self.match()["schedule_score"], 100)
        self.rows.extend([self.slot(0, kind="FREE"), self.slot(0, kind="BUSY")])
        self.assertEqual(self.match()["schedule_score"], 0)

    def test_empty_space_and_overlapping_commitments(self):
        from apps.schedules.intervals import free_intervals
        self.assertEqual(free_intervals([]), [(0, 1440)])
        self.assertEqual(free_intervals([(0, 1440)]), [])
        self.assertEqual(free_intervals([(600, 660), (540, 630), (780, 900)]),
                         [(0, 540), (660, 780), (900, 1440)])
        self.rows = [dict(self.slot(0, kind="BUSY"), start_time=720, end_time=780)]
        self.assertEqual(self.match()["schedule_score"], 100)
        self.rows.append(dict(self.slot(0, kind="STUDY"), start_time=540, end_time=600))
        self.assertEqual(self.match()["schedule_score"], 0)
        self.rows.clear()
        self.assertEqual(self.match()["schedule_score"], 100)

    def test_free_weekend_outside_goal_dates_is_not_a_calendar_conflict(self):
        # Reproduce a timetable that's busy Mon–Fri, free Sat and Sun.
        self.job.update(hours_per_week=16, end_date="2027-01-03", shifts=[
            self.slot(5, mandatory=True), self.slot(6, mandatory=True)])
        self.rows = [self.slot(d, kind="STUDY") for d in range(5)]
        self.pref.update(max_hours_per_week=16, available_to="2026-12-27")
        result = self.match()
        self.assertEqual(result["timetable_hours"], 16)
        self.assertEqual(result["matched_hours"], 16)
        self.assertEqual(result["schedule_score"], 100)
        self.assertEqual(result["duration_score"], 50)
        self.assertFalse(any("Xung đột ca bắt buộc:" in r for r in result["reasons"]))
        self.assertFalse(any("Ca tiếp nhận chưa khớp lịch rảnh:" in r for r in result["reasons"]))
        self.assertTrue(any("chỉ tham khảo" in r for r in result["goal_warnings"]))
        self.pref = None
        result = self.match()
        self.assertEqual(result["matched_hours"], 16)
        self.assertEqual(result["schedule_score"], 100)
        self.assertFalse(any("Xung đột" in r for r in result["reasons"]))

    def test_actual_weekend_busy_interval_still_reports_conflict(self):
        self.job.update(hours_per_week=8, shifts=[self.slot(5), self.slot(6)])
        self.pref = None
        self.rows = [self.slot(5, kind="BUSY")]
        result = self.match()
        self.assertEqual(result["schedule_score"], 0)
        self.assertIn("Xung đột ca bắt buộc: Thứ 7.", result["reasons"])
        self.assertNotIn("Xung đột ca bắt buộc: Thứ 7, Chủ nhật.", result["reasons"])

    def test_goal_dates_never_zero_out_free_weekend(self):
        self.job.update(shifts=[self.slot(5)])
        self.pref.update(available_to="2026-12-25")
        result = self.match()
        self.assertEqual(result["timetable_hours"], 4)
        self.assertEqual(result["schedule_score"], 100)
        self.assertEqual(result["matched_hours"], 4)
        self.assertTrue(result["goal_warnings"])
        self.assertFalse(any("Xung đột ca bắt buộc:" in r for r in result["reasons"]))

    def test_comparison_conflict_details_only_contain_real_busy_slots(self):
        from apps.schedules.comparison import compare
        self.pref.update(available_to="2026-12-25")
        report = compare([], [self.slot(5)], self.pref, date.fromisoformat(self.first),
                         date.fromisoformat(self.last), hours_per_week=4)
        self.assertEqual(report["conflicts"], [])
        self.assertEqual(report["score"], 100)
        self.assertTrue(report["goal_warnings"])

    def test_weekend_only_shifts_full_match_with_stale_goal(self):
        self.job.update(hours_per_week=16, end_date="2027-01-03", shifts=[
            dict(self.slot(5), end_time=960, mandatory=True),
            dict(self.slot(6), end_time=960, mandatory=True)])
        self.rows = [self.slot(d, kind="STUDY") for d in range(5)]
        self.pref.update(max_hours_per_week=1, available_from="2026-01-01",
                         available_to="2026-01-02")
        result = self.match()
        self.assertEqual(result["schedule_score"], 100)
        self.assertEqual(result["matched_hours"], 32)
        self.assertEqual(result["required_hours"], 32)
        self.assertEqual(result["weekly_offered_hours"], 16)
        self.assertTrue(result["schedule_compatible"])
        self.assertEqual(len(result["goal_warnings"]), 2)
        self.assertFalse(any("Xung đột" in reason for reason in result["reasons"]))
        self.job["hours_per_week"] = 48
        result = self.match()
        self.assertEqual(result["schedule_score"], 100)
        self.assertAlmostEqual(result["duration_score"], 33.3, places=1)
        self.assertIn("Tổng số giờ ca tiếp nhận trong tuần không đủ yêu cầu.", result["reasons"])

    def test_flexible_saturday_8_to_16_with_busy_7_to_11(self):
        self.job.update(hours_per_week=8, shifts=[
            dict(self.slot(5, mandatory=False), start_time=480, end_time=960)])
        self.rows = [dict(self.slot(5, kind="BUSY"), start_time=420, end_time=660)]
        result = self.match()
        self.assertEqual(result["schedule_score"], 62.5)
        self.assertEqual(result["daily_breakdown"][0]["free_minutes"], 300)
        self.assertEqual(result["daily_breakdown"][0]["offered_minutes"], 480)
        self.assertFalse(result["mandatory_conflict"])
        self.job["shifts"][0]["mandatory"] = True
        result = self.match()
        self.assertEqual(result["schedule_score"], 0)
        self.assertTrue(result["mandatory_conflict"])

    def test_equal_weight_each_day_not_weighted_by_shift_duration(self):
        self.job.update(hours_per_week=10, shifts=[
            dict(self.slot(0, mandatory=False), end_time=600),
            dict(self.slot(5, mandatory=False), end_time=960)])
        self.rows = [dict(self.slot(5, kind="STUDY"), end_time=720)]
        result = self.match()
        self.assertEqual(result["schedule_score"], 75)
        self.assertEqual(result["duration_score"], 60)
        self.job["shifts"][1]["mandatory"] = True
        self.assertEqual(self.match()["schedule_score"], 0)

    def test_one_minute_missed_mandatory_zeroes_entire_score(self):
        self.job.update(hours_per_week=12, shifts=[
            self.slot(0, mandatory=False), self.slot(5, mandatory=False), self.slot(6, mandatory=True)])
        self.rows = [dict(self.slot(6, kind="BUSY"), start_time=719, end_time=720)]
        result = self.match()
        self.assertEqual(result["schedule_score"], 0)
        self.assertFalse(result["eligible"])
        self.assertEqual([d["score"] for d in result["daily_breakdown"]], [100, 100, 0])
        self.assertFalse(recommend_opportunities(self.profile, self.rows, self.pref, [self.job], {}, self.today))

    def test_overlapping_shifts_on_same_day_count_once(self):
        self.job.update(hours_per_week=8, shifts=[
            dict(self.slot(5, mandatory=False), end_time=960),
            dict(self.slot(5, mandatory=True), start_time=600, end_time=720)])
        self.rows = [dict(self.slot(5, kind="BUSY"), start_time=480, end_time=600)]
        result = self.match()
        self.assertEqual(result["schedule_score"], 75)
        self.assertEqual(len(result["daily_breakdown"]), 1)
        self.assertEqual(result["daily_breakdown"][0]["offered_minutes"], 480)
        self.assertFalse(result["mandatory_conflict"])
