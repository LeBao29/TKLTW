from django.apps import apps
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.accounts.views import get_role_home_url
from apps.dashboard.overview import build_overview, fmt_int

from .base import PASSWORD, DashboardTestCase

OVERVIEW = "dashboard:overview"


class OverviewTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        for i in range(2):
            self.make_user(f"sv{i}@example.com")
        self.make_user("sv-pending@example.com", status=UserStatus.PENDING)
        self.make_user("dn0@example.com", role=UserRole.EMPLOYER)
        self.live = self.make_ready_opportunity(status="PUBLISHED")
        self.make_ready_opportunity(status="PENDING")
        self.make_ready_opportunity(status="PENDING")
        self.make_ready_opportunity(status="DRAFT")
        self.pending_company = self.make_company("cho@example.com", "Chờ duyệt", "0999999990", document=False)[1]
        student, profile = self.make_student("sv-cert@example.com")
        self.make_certificate(profile)
        reporter, _p = self.make_student("rp@example.com", "Người báo cáo")
        from apps.moderation import services
        services.submit_report(reporter=reporter, reason_type="scam", target_opportunity=self.live,
                               description="Doanh nghiệp yêu cầu nộp phí trước khi nhận việc.")

    def get(self, user):
        self.login_as(user)
        return self.client.get(reverse(OVERVIEW))

    def test_number_format(self):
        self.assertEqual((fmt_int(0), fmt_int(999), fmt_int(1240), fmt_int(1234567)), ("0", "999", "1.240", "1.234.567"))

    def test_superuser_sees_all_cards_and_tasks_with_correct_numbers(self):
        data = build_overview(self.make_admin("boss@example.com", superuser=True))
        cards = {c["label"]: c for c in data["cards"]}
        self.assertEqual(cards["Sinh viên"]["value"], 5)  # 3 + sv-cert + rp
        self.assertEqual(cards["Sinh viên"]["caption"], "4 đang hoạt động")
        self.assertEqual(cards["Doanh nghiệp"]["value"], 1 + 4 + 1)  # dn0 + 4 công ty của tin + công ty chờ duyệt
        self.assertEqual(cards["Tin học việc"]["value"], 3)  # 1 đang đăng + 2 chờ duyệt; không tính bản nháp
        self.assertEqual(cards["Tin học việc"]["caption"], "1 đang công khai")
        self.assertEqual(cards["Chờ kiểm duyệt"]["value"], 2)
        tasks = {t["label"]: t["count"] for t in data["tasks"]}
        self.assertEqual(tasks, {"Xác minh doanh nghiệp": 1, "Xác minh bằng cấp, chứng chỉ": 1,
                                 "Kiểm duyệt tin học việc": 2, "Báo cáo vi phạm": 1})
        self.assertFalse(data["empty"])

    def test_page_matches_mockup_content(self):
        resp = self.get(self.make_admin("boss@example.com", superuser=True))
        for text in ("Tổng quan hệ thống", "Công việc cần xử lý", "Xác minh doanh nghiệp", "Kiểm duyệt tin học việc",
                     "Báo cáo vi phạm", "Xem danh sách", "Chờ kiểm duyệt"):
            self.assertContains(resp, text)
        self.assertContains(resp, reverse("moderation:report-list") + "?status=OPEN")
        self.assertContains(resp, reverse("moderation:opportunity-list") + "?status=PENDING")

    def test_each_block_requires_its_own_permission(self):
        data = build_overview(self.make_admin("a@example.com", codes=["moderation.verify_company"]))
        self.assertEqual([t["label"] for t in data["tasks"]], ["Xác minh doanh nghiệp"])
        self.assertEqual(data["cards"], [])
        data = build_overview(self.make_admin("b@example.com", codes=["accounts.manage_students"]))
        self.assertEqual([c["label"] for c in data["cards"]], ["Sinh viên"])
        self.assertEqual(data["tasks"], [])
        data = build_overview(self.make_admin("c@example.com", codes=["moderation.handle_report"]))
        self.assertEqual([t["label"] for t in data["tasks"]], ["Báo cáo vi phạm"])
        data = build_overview(self.make_admin("d@example.com", codes=["dashboard.view_statistics"]))
        self.assertEqual({c["label"] for c in data["cards"]}, {"Sinh viên", "Doanh nghiệp", "Tin học việc"})
        self.assertTrue(data["can_view_stats"])

    def test_admin_without_permissions_sees_empty_state_not_data(self):
        resp = self.get(self.make_admin("nobody@example.com"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "chưa được cấp quyền xem mục nào")
        self.assertNotContains(resp, "Công việc cần xử lý")

    def test_access_control(self):
        self.client.logout()
        self.assertIn(reverse("accounts:admin-login"), self.client.get(reverse(OVERVIEW)).url)
        student, _p = self.make_student("sv-x@example.com")
        self.login_as(student)
        self.assertEqual(self.client.get(reverse(OVERVIEW)).status_code, 403)
        self.login_as(self.make_user("dn-x@example.com", role=UserRole.EMPLOYER))
        self.assertEqual(self.client.get(reverse(OVERVIEW)).status_code, 403)

    def test_admin_home_and_login_land_on_overview(self):
        admin = self.make_admin("home@example.com", codes=["dashboard.view_statistics"])
        self.assertEqual(get_role_home_url(admin), reverse(OVERVIEW))
        resp = self.client.post(reverse("accounts:admin-login"), {"identifier": "home@example.com", "password": PASSWORD})
        self.assertRedirects(resp, reverse(OVERVIEW))

    def test_statistics_pages_require_view_permission(self):
        for name in ("users", "opportunities", "applications"):
            self.login_as(self.make_admin(f"nope-{name}@example.com", codes=["accounts.manage_students"]))
            self.assertEqual(self.client.get(reverse(f"dashboard:{name}")).status_code, 403, name)
        self.client.logout()
        self.assertIn(reverse("accounts:admin-login"), self.client.get(reverse("dashboard:users")).url)

    def test_overview_is_read_only(self):
        before = (apps.get_model("moderation", "AuditLog").objects.count(), apps.get_model("opportunities", "Opportunity").objects.count())
        self.get(self.make_admin("boss@example.com", superuser=True))
        after = (apps.get_model("moderation", "AuditLog").objects.count(), apps.get_model("opportunities", "Opportunity").objects.count())
        self.assertEqual(before, after)
