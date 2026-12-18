"""Phân quyền quản trị chi tiết trên Django Group/Permission (ROADMAP mục 6.1, MD082).

Chỉ các quyền trong ``MANAGED_PERMISSIONS`` được gán qua giao diện; module mới (MD083+) thêm dòng vào đây.
"""
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

# (mã "app_label.codename", nhãn hiển thị)
MANAGED_PERMISSIONS = (
    ("accounts.manage_students", "Xem, khóa/mở khóa tài khoản sinh viên"),
    ("accounts.manage_companies", "Xem, khóa/mở khóa tài khoản doanh nghiệp"),
    ("accounts.create_admin_account", "Tạo tài khoản quản trị"),
    ("accounts.manage_permissions", "Phân quyền người dùng và nhóm quản trị"),
    ("moderation.verify_certificate", "Xác minh bằng cấp, chứng chỉ"),
    ("moderation.verify_company", "Xác thực doanh nghiệp"),
    ("moderation.handle_report", "Xử lý báo cáo vi phạm"),
    ("moderation.monitor_opportunities", "Theo dõi trạng thái tin toàn hệ thống"),
    ("moderation.review_opportunity", "Duyệt/từ chối tin học việc"),
    ("moderation.moderate_content", "Kiểm duyệt nội dung và gỡ tin vi phạm"),
    *((f"catalogs.{action}_{model}", f"{label}: {verb}")
      for model, label in (("school", "Trường"), ("major", "Ngành"), ("position", "Vị trí"), ("skill", "Kỹ năng"))
      for action, verb in (("view", "Xem"), ("add", "Thêm"), ("change", "Sửa"), ("delete", "Xóa"))),
    ("dashboard.view_statistics", "Xem thống kê hệ thống"),
    ("dashboard.export_statistics", "Xuất báo cáo thống kê"),
)
LABELS = dict(MANAGED_PERMISSIONS)

DEFAULT_GROUPS = {
    "Quản lý tài khoản": ["accounts.manage_students", "accounts.manage_companies"],
    "Kiểm duyệt hồ sơ": ["moderation.verify_certificate", "moderation.verify_company"],
    "Kiểm duyệt tin tuyển dụng": [
        "moderation.monitor_opportunities", "moderation.review_opportunity", "moderation.moderate_content",
    ],
    "Xử lý báo cáo": ["moderation.handle_report"],
    "Thống kê": ["dashboard.view_statistics", "dashboard.export_statistics"],
    "Quản trị hệ thống": [code for code, _ in MANAGED_PERMISSIONS],
}


def split(code: str):
    app_label, codename = code.split(".", 1)
    return app_label, codename


def code_of(permission: Permission) -> str:
    return f"{permission.content_type.app_label}.{permission.codename}"


def _query(codes):
    q = Q(pk__in=[])
    for code in codes:
        app_label, codename = split(code)
        q |= Q(content_type__app_label=app_label, codename=codename)
    return q


def permissions_for(codes):
    """Permission thực sự tồn tại ứng với các mã (app chưa cài thì bị bỏ qua)."""
    return Permission.objects.filter(_query(codes)).select_related("content_type")


def existing_managed_codes() -> list:
    present = {code_of(p) for p in permissions_for(LABELS)}
    return [code for code, _ in MANAGED_PERMISSIONS if code in present]


def group_codes(group) -> set:
    return {code_of(p) for p in group.permissions.select_related("content_type")}


def group_is_managed(group) -> bool:
    """Nhóm chỉ chứa quyền thuộc danh sách quản lý (mới được gán qua giao diện)."""
    return group_codes(group) <= set(LABELS)


def user_direct_codes(user) -> set:
    return {code_of(p) for p in user.user_permissions.select_related("content_type")} & set(LABELS)


def user_group_ids(user) -> set:
    return set(user.groups.values_list("pk", flat=True))


def grantable_codes(actor) -> set:
    """Tập quyền actor được phép trao cho người khác: superuser -> tất cả; còn lại chỉ quyền mình đang có."""
    codes = existing_managed_codes()
    if actor.is_superuser:
        return set(codes)
    return {c for c in codes if actor.has_perm(c)}


def seed_default_groups(*, reset: bool = False) -> dict:
    """Tạo các nhóm mặc định. Không ghi đè nhóm đã có (tránh mất chỉnh sửa của admin) trừ khi reset=True."""
    result = {}
    for name, codes in DEFAULT_GROUPS.items():
        group, created = Group.objects.get_or_create(name=name)
        if created or reset:
            group.permissions.set(permissions_for(codes))
        result[name] = "created" if created else ("reset" if reset else "kept")
    return result
