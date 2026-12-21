"""Nghiệp vụ quản trị tài khoản: MD075, MD079 (khóa/mở khóa), MD081 (tạo admin), MD082 (phân quyền).

Quy tắc chung (IPO): chỉ quản trị viên có quyền tương ứng; hành động nhạy cảm lưu người thao tác, thời điểm,
đối tượng, lý do (AuditLog); không cho phép tự nâng quyền; trạng thái đã đổi -> từ chối và yêu cầu tải lại.
"""
import logging

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from . import rbac
from .audit import log_event
from .models import User, UserRole, UserStatus
from .validators import normalize_email, normalize_phone

logger = logging.getLogger(__name__)

REASON_MIN, REASON_MAX = 10, 500

PERMISSION_FOR_ROLE = {
    UserRole.STUDENT: "accounts.manage_students",
    UserRole.EMPLOYER: "accounts.manage_companies",
}


class AdminActionError(Exception):
    """Lỗi nghiệp vụ hiển thị được cho quản trị viên. ``code``: not_found | forbidden | conflict | invalid."""

    def __init__(self, message, code="invalid"):
        super().__init__(message)
        self.message = message
        self.code = code


def require_permission(actor, perm: str) -> None:
    if not (actor.is_authenticated and actor.role == UserRole.ADMIN and actor.can_login and actor.has_perm(perm)):
        raise AdminActionError("Bạn không có quyền thực hiện thao tác này.", "forbidden")


def clean_reason(reason: str) -> str:
    reason = (reason or "").strip()
    if len(reason) < REASON_MIN:
        raise AdminActionError(f"Lý do cần ít nhất {REASON_MIN} ký tự.", "invalid")
    if len(reason) > REASON_MAX:
        raise AdminActionError(f"Lý do tối đa {REASON_MAX} ký tự.", "invalid")
    return reason


# ------------------------------------------------------------------ MD075 / MD079
def change_account_status(*, actor, target_id, role, action, reason, request=None, notify=True, report_id=None) -> User:
    """Khóa/mở khóa tài khoản sinh viên (role=STUDENT) hoặc doanh nghiệp (role=EMPLOYER)."""
    if role not in PERMISSION_FOR_ROLE or action not in ("lock", "unlock"):
        raise AdminActionError("Yêu cầu không hợp lệ.", "invalid")
    if report_id is None:
        require_permission(actor, PERMISSION_FOR_ROLE[role])
    else:
        # A report moderator may only lock the account targeted by their active report.
        from apps.moderation.models import Report
        require_permission(actor, "moderation.handle_report")
        if not actor.has_perm(PERMISSION_FOR_ROLE[role]):
            require_permission(actor, "moderation.lock_reported_account")
        if action != "lock" or not Report.objects.filter(pk=report_id, target_user_id=target_id,
                status="IN_REVIEW").filter(
                    **({} if actor.is_superuser else {"assigned_to_id": actor.pk})).exists():
            raise AdminActionError("Không có báo cáo đang xử lý phù hợp.", "forbidden")
    reason = clean_reason(reason)

    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=target_id, role=role).first()
        if target is None:
            raise AdminActionError("Không tìm thấy tài khoản.", "not_found")
        if target.pk == actor.pk:
            raise AdminActionError("Không thể tự khóa tài khoản của chính mình.", "forbidden")
        previous = target.status
        if action == "lock":
            if previous == UserStatus.LOCKED:
                raise AdminActionError("Tài khoản đã bị khóa trước đó. Hãy tải lại trang.", "conflict")
            target.status, target.is_active = UserStatus.LOCKED, False
        else:
            if previous != UserStatus.LOCKED:
                raise AdminActionError("Tài khoản không ở trạng thái bị khóa. Hãy tải lại trang.", "conflict")
            # Khôi phục trạng thái trước khi khóa: đã xác thực -> ACTIVE, chưa -> PENDING.
            target.status = UserStatus.ACTIVE if target.verified_at else UserStatus.PENDING
            target.is_active = True
        target.save(update_fields=["status", "is_active", "updated_at"])
        log_event(
            f"account_{action}ed",
            actor=actor,
            target=target,
            request=request,
            reason=reason,
            previous_status=previous,
            new_status=target.status,
            role=role,
        )
    if notify:
        notify_status_change(target, action, reason)
    return target


def notify_status_change(user, action, reason) -> None:
    """Người bị khóa không thấy thông báo trong ứng dụng, nên báo qua email."""
    try:
        body = render_to_string("accounts/email/account_status.txt", {"action": action, "reason": reason})
        subject = "Tài khoản InternDN đã bị khóa" if action == "lock" else "Tài khoản InternDN đã được mở khóa"
        send_mail(subject, body, None, [user.email], fail_silently=False)
    except Exception:  # noqa: BLE001 - lỗi SMTP không hoàn tác việc khóa
        logger.exception("Không gửi được email trạng thái tài khoản user=%s", user.pk)


# ---------------------------------------------------------------------- MD081
class AdminCreateResult:
    def __init__(self, user, email_sent):
        self.user, self.email_sent = user, email_sent


def _check_groups_grantable(actor, groups) -> None:
    allowed = rbac.grantable_codes(actor)
    for group in groups:
        if not rbac.group_is_managed(group):
            if not actor.is_superuser:
                raise AdminActionError(f"Nhóm “{group.name}” chứa quyền ngoài danh sách quản lý.", "forbidden")
            continue
        missing = rbac.group_codes(group) - allowed
        if missing:
            raise AdminActionError(
                f"Bạn không thể gán nhóm “{group.name}” vì chưa có đủ các quyền của nhóm đó.", "forbidden"
            )


def create_admin_account(*, actor, email, phone, group_ids, request=None) -> AdminCreateResult:
    """Tạo tài khoản ADMIN (ACTIVE, mật khẩu chưa đặt). Người mới đặt mật khẩu qua 'Quên mật khẩu' bằng OTP."""
    require_permission(actor, "accounts.create_admin_account")
    email = normalize_email(email)
    try:
        phone = normalize_phone(phone) if phone else None
    except ValidationError as exc:
        raise AdminActionError(exc.messages[0], "invalid") from exc
    groups = list(Group.objects.filter(pk__in=list(group_ids)))
    if not groups or len(groups) != len(set(group_ids)):
        raise AdminActionError("Cần chọn ít nhất một nhóm quyền hợp lệ cho tài khoản quản trị.", "invalid")
    _check_groups_grantable(actor, groups)

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=None,  # mật khẩu không dùng được cho đến khi người dùng tự đặt
                phone=phone,
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
                is_staff=True,
                verified_at=timezone.now(),
            )
            user.groups.set(groups)
            log_event(
                "admin_created",
                actor=actor,
                target=user,
                request=request,
                groups=[g.name for g in groups],
            )
    except IntegrityError as exc:
        if User.objects.filter(email=email).exists():
            raise AdminActionError("Email này đã được sử dụng.", "invalid") from exc
        raise AdminActionError("Số điện thoại này đã được sử dụng.", "invalid") from exc

    return AdminCreateResult(user, _send_invite(user, groups, request))


def _send_invite(user, groups, request) -> bool:
    path = reverse("accounts:forgot-password")
    url = request.build_absolute_uri(path) if request is not None else path
    try:
        body = render_to_string("accounts/email/admin_invite.txt", {"url": url, "groups": [g.name for g in groups]})
        send_mail("Tài khoản quản trị InternDN", body, None, [user.email], fail_silently=False)
        return True
    except Exception:  # noqa: BLE001
        logger.exception("Không gửi được thư mời quản trị user=%s", user.pk)
        return False


# ---------------------------------------------------------------------- MD082
def _validate_codes(codes) -> set:
    codes = set(codes)
    unknown = codes - set(rbac.LABELS)
    if unknown:
        raise AdminActionError("Có quyền không nằm trong danh sách được phép gán.", "invalid")
    missing = codes - set(rbac.existing_managed_codes())
    if missing:
        raise AdminActionError("Có quyền chưa được cài đặt trong hệ thống.", "invalid")
    return codes


def set_group_permissions(*, actor, group, codes, request=None) -> dict:
    require_permission(actor, "accounts.manage_permissions")
    codes = _validate_codes(codes)
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=group.pk)
        if not actor.is_superuser and group.user_set.filter(pk=actor.pk).exists():
            raise AdminActionError("Không thể tự thay đổi quyền của nhóm mà bạn đang thuộc về.", "forbidden")
        if not rbac.group_is_managed(group) and not actor.is_superuser:
            raise AdminActionError("Nhóm này chứa quyền ngoài danh sách quản lý.", "forbidden")
        before = rbac.group_codes(group) & set(rbac.LABELS)
        added, removed = codes - before, before - codes
        if not added <= rbac.grantable_codes(actor):
            raise AdminActionError("Bạn không thể trao quyền mà chính mình chưa có.", "forbidden")
        group.permissions.remove(*rbac.permissions_for(removed))
        group.permissions.add(*rbac.permissions_for(added))
        if added or removed:
            log_event(
                "group_permissions_changed", actor=actor, target=group, request=request,
                added=sorted(added), removed=sorted(removed),
            )
    return {"added": sorted(added), "removed": sorted(removed)}


def set_user_access(*, actor, target_id, group_ids, codes, request=None) -> dict:
    """Gán nhóm và quyền riêng cho một tài khoản quản trị."""
    require_permission(actor, "accounts.manage_permissions")
    codes = _validate_codes(codes)
    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=target_id, role=UserRole.ADMIN, admin_removed_at__isnull=True).first()
        if target is None:
            raise AdminActionError("Không tìm thấy tài khoản quản trị.", "not_found")
        if target.pk == actor.pk:
            raise AdminActionError("Không thể tự thay đổi quyền của chính mình.", "forbidden")
        if target.is_superuser and not actor.is_superuser:
            raise AdminActionError("Chỉ siêu quản trị mới được thay đổi quyền của siêu quản trị.", "forbidden")

        new_groups = list(Group.objects.filter(pk__in=list(group_ids)))
        if len(new_groups) != len(set(group_ids)):
            raise AdminActionError("Có nhóm không tồn tại.", "invalid")
        old_group_ids = rbac.user_group_ids(target)
        added_groups = [g for g in new_groups if g.pk not in old_group_ids]
        _check_groups_grantable(actor, added_groups)

        before = rbac.user_direct_codes(target)
        added, removed = codes - before, before - codes
        if not added <= rbac.grantable_codes(actor):
            raise AdminActionError("Bạn không thể trao quyền mà chính mình chưa có.", "forbidden")

        target.groups.set(new_groups)
        target.user_permissions.remove(*rbac.permissions_for(removed))
        target.user_permissions.add(*rbac.permissions_for(added))
        log_event(
            "user_access_changed", actor=actor, target=target, request=request,
            groups_before=sorted(old_group_ids), groups_after=sorted(g.pk for g in new_groups),
            added=sorted(added), removed=sorted(removed),
        )
    return {"added": sorted(added), "removed": sorted(removed)}


def remove_admin_account(*, actor, target_id, reason, request=None):
    """Revoke an administrator while retaining their identity in historical records."""
    if not (actor.is_authenticated and actor.role == UserRole.ADMIN and actor.can_login and actor.is_superuser):
        raise AdminActionError("Chỉ SuperAdmin được xóa quản trị viên.", "forbidden")
    reason = clean_reason(reason)
    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=target_id, role=UserRole.ADMIN,
                                                         admin_removed_at__isnull=True).first()
        if target is None:
            raise AdminActionError("Không tìm thấy quản trị viên.", "not_found")
        if target.is_superuser or target.pk == actor.pk:
            raise AdminActionError("Không thể xóa SuperAdmin hoặc tài khoản của chính mình.", "forbidden")
        now = timezone.now()
        target.admin_removed_at = now
        target.status, target.is_active, target.is_staff = UserStatus.LOCKED, False, False
        target.set_unusable_password()
        target.save(update_fields=["admin_removed_at", "status", "is_active", "is_staff", "password", "updated_at"])
        target.groups.clear()
        target.user_permissions.clear()
        target.verification_tokens.filter(used_at__isnull=True).update(used_at=now)
        # A removed reviewer must not leave in-progress reports stranded.
        from django.apps import apps
        released = 0
        if apps.is_installed("apps.moderation"):
            report = apps.get_model("moderation", "Report")
            released = report.objects.filter(assigned_to=target, status="IN_REVIEW").update(
                status="OPEN", assigned_to=None, updated_at=now)
        log_event("admin_removed", actor=actor, target=target, request=request, reason=reason,
                  reopened_reports=released)
    return target
