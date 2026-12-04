"""Nhật ký bảo mật cho tài khoản (ghi log lỗi/thao tác quan trọng theo IPO).

Luôn ghi vào logger ``accounts.security``. Nếu app ``moderation`` đã có model ``AuditLog``
(append-only, schema ở ROADMAP mục 6.1) thì ghi thêm một dòng vào đó. Không bao giờ ghi
mật khẩu, OTP, token hay hash.
"""
import logging

from django.apps import apps
from django.db import transaction

from .throttle import client_ip

security_logger = logging.getLogger("accounts.security")

_FORBIDDEN_FRAGMENTS = ("password", "otp", "token", "secret", "hash")
_FORBIDDEN_EXACT = {"code"}


def _clean(metadata: dict) -> dict:
    return {
        k: v
        for k, v in metadata.items()
        if k.lower() not in _FORBIDDEN_EXACT and not any(f in k.lower() for f in _FORBIDDEN_FRAGMENTS)
    }


def log_event(action: str, *, actor=None, target=None, request=None, reason: str = "", level=logging.INFO, **metadata):
    meta = _clean(metadata)
    if request is not None:
        meta["ip"] = client_ip(request)
    target_id = getattr(target, "pk", None)
    security_logger.log(
        level,
        "%s actor=%s target=%s reason=%s meta=%s",
        action,
        getattr(actor, "pk", None),
        target_id,
        reason,
        meta,
    )
    try:
        audit_model = apps.get_model("moderation", "AuditLog")
    except LookupError:
        return
    try:
        with transaction.atomic():  # savepoint: lỗi ghi audit không làm hỏng giao dịch nghiệp vụ
            audit_model.objects.create(
                actor=actor if getattr(actor, "pk", None) else None,
                action=action,
                target_type=target._meta.label if target is not None else "",
                target_id=target_id,
                reason=reason,
                metadata=meta,
            )
    except Exception:  # noqa: BLE001 - audit không được làm hỏng luồng đăng nhập/đăng ký
        security_logger.exception("Không ghi được AuditLog cho %s", action)
