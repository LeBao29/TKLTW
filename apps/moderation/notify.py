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
