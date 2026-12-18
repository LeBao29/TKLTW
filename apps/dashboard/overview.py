"""Tổng quan quản trị (mockup 09-admin): số liệu và việc cần xử lý, chỉ hiện phần người xem có quyền."""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.moderation import opportunity_services as opp_svc

from . import periods

VIEW_STATS = "dashboard.view_statistics"


def fmt_int(n: int) -> str:
    """1240 -> '1.240' (kiểu Việt Nam)."""
    return f"{n:,}".replace(",", ".")


def _allowed(user, perms) -> bool:
    return any(user.has_perm(p) for p in perms)


def build_overview(user) -> dict:
    User = get_user_model()
    cards, tasks = [], []

    if _allowed(user, ("accounts.manage_students", VIEW_STATS)):
        qs = User.objects.filter(role=UserRole.STUDENT)
        cards.append(("Sinh viên", qs.count(), f"{qs.filter(status=UserStatus.ACTIVE).count()} đang hoạt động"))
    if _allowed(user, ("accounts.manage_companies", VIEW_STATS)):
        qs = User.objects.filter(role=UserRole.EMPLOYER)
        cards.append(("Doanh nghiệp", qs.count(), f"{qs.filter(status=UserStatus.ACTIVE).count()} đang hoạt động"))
    if _allowed(user, (opp_svc.PERM_MONITOR, VIEW_STATS)):
        Opp = opp_svc.opportunity_model()
        public = opp_svc.public_queryset(today=periods.today_vn()).count()
        cards.append(("Tin học việc", Opp.objects.exclude(status="DRAFT").count(), f"{public} đang công khai"))
    queue = None
    if _allowed(user, (opp_svc.PERM_REVIEW, opp_svc.PERM_MONITOR)):
        queue = opp_svc.queue_counts()
        cards.append(("Chờ kiểm duyệt", queue["opportunities_pending"], "tin học việc"))

    definitions = [
        ("moderation.verify_company", "Xác minh doanh nghiệp", "companies_pending", "moderation:company-list", "?status=PENDING"),
        ("moderation.verify_certificate", "Xác minh bằng cấp, chứng chỉ", "certificates_pending", "moderation:certificate-list", "?status=PENDING"),
        (opp_svc.PERM_REVIEW, "Kiểm duyệt tin học việc", "opportunities_pending", "moderation:opportunity-list", "?status=PENDING"),
        ("moderation.handle_report", "Báo cáo vi phạm", "reports_open", "moderation:report-list", "?status=OPEN"),
    ]
    if any(user.has_perm(d[0]) for d in definitions):
        queue = queue or opp_svc.queue_counts()
        for perm, label, key, url_name, query in definitions:
            if user.has_perm(perm):
                tasks.append({"label": label, "count": queue[key], "display": fmt_int(queue[key]), "url": reverse(url_name) + query})

    return {
        "cards": [{"label": l, "value": v, "display": fmt_int(v), "caption": c} for l, v, c in cards],
        "tasks": tasks,
        "can_view_stats": user.has_perm(VIEW_STATS),
        "empty": not cards and not tasks and not user.has_perm(VIEW_STATS),
    }
