from apps.moderation import content_rules

from .helpers import ModerationTestCase


class ContentRulesTests(ModerationTestCase):
    def codes(self, text):
        return {f.code for f in content_rules.scan_text(text)}

    def test_each_default_rule_detects_its_pattern(self):
        cases = {
            "fee": "Sinh viên cần đóng phí 500.000đ để giữ chỗ", "mlm": "Làm việc theo mô hình đa cấp",
            "gambling": "Hỗ trợ chạy quảng cáo casino", "off_platform": "Liên hệ Zalo: 0912 345 678 để nhận việc",
            "unrealistic": "Việc nhẹ lương cao, không cần kinh nghiệm",
        }
        for code, text in cases.items():
            self.assertIn(code, self.codes(text), code)

    def test_clean_text_has_no_flags_and_is_case_insensitive(self):
        self.assertEqual(self.codes("Thực tập Python backend, được mentor hướng dẫn, hỗ trợ phụ cấp đi lại."), set())
        self.assertIn("fee", self.codes("ĐẶT CỌC trước khi nhận việc"))

    def test_excerpt_is_short_and_extra_rules_are_supported(self):
        flags = content_rules.scan_text("a" * 200 + " đặt cọc " + "b" * 200)
        self.assertLessEqual(len(flags[0].excerpt), 80)
        with self.settings(MODERATION_EXTRA_RULES=[("secret", "Từ khóa riêng", r"từ-khóa-lạ")]):
            self.assertIn("secret", self.codes("có từ-khóa-lạ ở đây"))

    def test_scan_opportunity_reads_all_text_fields(self):
        opp = self.make_ready_opportunity(benefits="Hoàn tiền sau khi nộp phí đào tạo")
        self.assertIn("fee", {f.code for f in content_rules.scan_opportunity(opp)})
