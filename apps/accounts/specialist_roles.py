"""Proposed specialist groups; provisioning is explicit, never on login."""
from .rbac import MANAGED_PERMISSIONS

SPECIALIST_GROUPS = {
    "Ban quản lý hồ sơ sinh viên": ("accounts.manage_students",),
    "Ban quản lý hồ sơ doanh nghiệp": ("accounts.manage_companies", "moderation.verify_company"),
    "Ban kiểm duyệt minh chứng": ("moderation.verify_certificate",),
    "Ban kiểm duyệt tin đăng": ("moderation.monitor_opportunities", "moderation.review_opportunity", "moderation.moderate_content"),
    "Ban xử lý báo cáo vi phạm": ("moderation.handle_report",),
    "Ban quản lý danh mục": tuple(code for code, _ in MANAGED_PERMISSIONS if code.startswith("catalogs.")),
    "Ban thống kê và báo cáo": ("dashboard.view_statistics", "dashboard.export_statistics"),
}
