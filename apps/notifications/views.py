
from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required

from .models import Notification
from .services import (
    get_user_notifications,
    get_unread_count,
    mark_notification_as_read,
    mark_all_notifications_as_read,
)


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
def notification_list(request):

    notifications = get_user_notifications(
        user=request.user
    )

    unread_count = get_unread_count(
        user=request.user
    )

    layout = (
        "layouts/student.html"
        if request.user.role == UserRole.STUDENT
        else "layouts/employer.html"
    )

    return render(
        request,
        "notifications/list.html",
        {
            "notifications": notifications,
            "unread_count": unread_count,
            "layout": layout,
        },
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
def notification_unread_count(request):

    return JsonResponse({
        "unread_count": get_unread_count(
            user=request.user
        )
    })


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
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


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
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
