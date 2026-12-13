
"""Business services for in-app notifications."""

from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Notification, NotificationType


def create_notification(recipient, type=None, title=None, body=None, target_url=None, *, notification_type=None):
    """Create a validated notification for one recipient."""

    title = (title or "").strip()
    body = (body or "").strip()
    target_url = (target_url or "").strip()

    if not recipient or not recipient.pk:
        raise ValidationError("Người nhận không hợp lệ.")

    if not title:
        raise ValidationError("Tiêu đề không được để trống.")

    if not body:
        raise ValidationError("Nội dung không được để trống.")

    if type is not None and notification_type is not None and type != notification_type:
        raise ValidationError("Loại thông báo không nhất quán.")
    if notification_type is not None and notification_type not in NotificationType.values:
        raise ValidationError("Loại thông báo không hợp lệ.")
    notification_type = notification_type if notification_type is not None else (type if type is not None else NotificationType.SYSTEM)
    if not isinstance(notification_type, str) or not notification_type.strip() or len(notification_type) > 60:
        raise ValidationError("Loại thông báo không hợp lệ.")

    if target_url:
        parsed_url = urlsplit(target_url)

        if (
            not target_url.startswith("/")
            or target_url.startswith("//")
            or parsed_url.scheme
            or parsed_url.netloc
            or "\\" in target_url
            or any(ord(char) < 32 for char in target_url)
        ):
            raise ValidationError(
                "Đường dẫn thông báo phải là đường dẫn nội bộ."
            )

    notification = Notification(
        recipient=recipient,
        type=notification_type,
        title=title,
        body=body,
        target_url=target_url,
    )

    notification.full_clean()
    notification.save()

    return notification


def get_user_notifications(*, user):
    """Return notifications belonging to the current user."""

    return Notification.objects.filter(
        recipient=user
    ).order_by("-created_at", "-pk")


def get_unread_notifications(*, user):
    """Return unread notifications belonging to the user."""

    return get_user_notifications(
        user=user
    ).filter(read_at__isnull=True)


def get_unread_count(*, user):
    """Return the number of unread notifications."""

    return get_unread_notifications(user=user).count()


def mark_notification_as_read(*, user, notification_id):
    """Mark an owned notification as read."""

    notification = get_user_notifications(user=user).get(
        pk=notification_id
    )

    if notification.read_at is None:
        Notification.objects.filter(
            pk=notification.pk,
            recipient=user,
            read_at__isnull=True,
        ).update(
            read_at=timezone.now(),
            updated_at=timezone.now(),
        )

        notification.refresh_from_db()

    return notification


def mark_all_notifications_as_read(*, user):
    """Mark all unread notifications of one user as read."""

    now = timezone.now()

    return get_unread_notifications(user=user).update(
        read_at=now,
        updated_at=now,
    )
