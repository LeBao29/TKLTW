
from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.cache import never_cache

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required

from .models import Notification
from .services import (
    get_user_notifications,
    get_unread_count,
    get_unread_notifications,
    mark_notification_as_read,
    mark_all_notifications_as_read,
)


@role_required(UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN)
def notification_list(request):

    notifications = get_user_notifications(
        user=request.user
    )

    unread_count = get_unread_count(
        user=request.user
    )

    layout = {
        UserRole.STUDENT: "layouts/student.html",
        UserRole.EMPLOYER: "layouts/employer.html",
        UserRole.ADMIN: "layouts/admin.html",
    }[request.user.role]

    return render(
        request,
        "notifications/list.html",
        {
            "notifications": notifications,
            "unread_count": unread_count,
            "layout": layout,
        },
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN)
@require_GET
@never_cache
def notification_unread_count(request):
    unread = get_unread_notifications(user=request.user)
    count = unread.count()
    latest = unread.values("id", "title", "body", "type").first() if count else None
    if latest:
        latest["body"] = latest["body"][:320]
    return JsonResponse({"unread_count": count, "latest_unread": latest})


@role_required(UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN)
@require_POST
def notification_mark_read(request, pk):

    try:
        mark_notification_as_read(
            user=request.user,
            notification_id=pk,
        )

    except Notification.DoesNotExist as exc:
        raise Http404(
            "Không tìm thấy thông báo."
        ) from exc

    return redirect("notifications:list")


@role_required(UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN)
@require_POST
def notification_mark_all_read(request):

    mark_all_notifications_as_read(
        user=request.user
    )

    messages.success(
        request,
        "Đã đánh dấu tất cả thông báo là đã đọc.",
    )

    return redirect("notifications:list")
