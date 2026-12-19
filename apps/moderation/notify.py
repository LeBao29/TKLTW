"""Cầu nối gửi thông báo trong ứng dụng tới service của Thu An (notifications).

Hợp đồng: ``create_notification(recipient, type, title, body, target_url=None)``; đường dẫn có thể đổi bằng
``settings.MODERATION_NOTIFY_FUNC``. Thông báo lỗi không bao giờ làm hỏng quyết định đã lưu.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)
DEFAULT_FUNC = "apps.notifications.services.create_notification"


def notify(recipient, type, title, body, target_url=None) -> bool:
    path = getattr(settings, "MODERATION_NOTIFY_FUNC", DEFAULT_FUNC)
    try:
        func = import_string(path)
    except ImportError:
        logger.warning("Chưa có service thông báo (%s); bỏ qua thông báo '%s'.", path, type)
        return False
    try:
        func(recipient=recipient, type=type, title=title, body=body, target_url=target_url)
    except Exception:  # noqa: BLE001
        logger.exception("Gửi thông báo thất bại type=%s recipient=%s", type, getattr(recipient, "pk", None))
        return False
    return True


def notify_review_admins(permission, title, body, url_name, object_id, *, notification_type="SYSTEM"):
    """Alert active admins who can actually process an incoming request.

    Called after a successful submission, inside its transaction where available.
    Each delivery uses a savepoint so a failed notification cannot break the
    surrounding submission. Staged app configurations remain independent.
    """
    from django.apps import apps
    from django.db import transaction
    from django.urls import NoReverseMatch, reverse
    from apps.accounts.models import User, UserRole, UserStatus

    if not apps.is_installed("apps.moderation") or not apps.is_installed("apps.notifications"):
        return
    try:
        target_url = reverse(url_name, args=[object_id])
    except NoReverseMatch:
        logger.warning("Không có URL kiểm duyệt %s; bỏ qua thông báo.", url_name)
        return
    admins = User.objects.filter(
        role=UserRole.ADMIN, is_active=True, status=UserStatus.ACTIVE
    ).prefetch_related("groups__permissions", "user_permissions")
    for admin in admins:
        if admin.has_perm(permission):
            with transaction.atomic():
                notify(admin, notification_type, title, body, target_url=target_url)
