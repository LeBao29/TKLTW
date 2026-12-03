"""Nghiệp vụ Kiểm duyệt & Quản trị hệ thống (MD031, MD075-MD087).

Mọi thao tác nhạy cảm đều kiểm tra quyền, chạy trong transaction, ghi AuditLog
và gọi hợp đồng thông báo của app notifications (nếu đã sẵn sàng).
"""
import logging
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserRole, UserStatus
from .models import AuditLog, Report, ReportStatus

logger = logging.getLogger("moderation.audit")

_SENSITIVE_KEYS = ("password", "otp", "token", "secret", "hash")


def _sanitize_meta(meta: dict | None) -> dict:
    if not meta:
        return {}
    return {k: v for k, v in meta.items() if not any(s in k.lower() for s in _SENSITIVE_KEYS)}


def record_audit(
    *,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: int | None,
    reason: str = "",
    metadata: dict | None = None,
) -> AuditLog:
    clean_meta = _sanitize_meta(metadata)
    logger.info(
        "AUDIT action=%s actor=%s target=%s:%s reason=%s",
        action,
        getattr(actor, "pk", None),
        target_type,
        target_id,
        reason,
    )
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        target_type=target_type,
        target_id=target_id,
        reason=reason,
        metadata=clean_meta,
    )


def notify_user(recipient: User | None, *, notif_type: str, title: str, body: str, target_url: str = ""):
    """Gọi hợp đồng thông báo của Thu An (apps.notifications) một cách an toàn."""
    if not recipient or not getattr(recipient, "pk", None):
        return
    try:
        notif_model = apps.get_model("notifications", "Notification")
    except LookupError:
        return
    try:
        with transaction.atomic():
            notif_model.objects.create(
                recipient=recipient,
                type=notif_type,
                title=title[:150],
                body=body,
                target_url=target_url[:255],
            )
    except Exception:  # noqa: BLE001
        logger.exception("Không gửi được thông báo tới user=%s", recipient.pk)


def _ensure_admin(actor: User):
    if not actor or not actor.is_authenticated or not actor.is_active or actor.status != UserStatus.ACTIVE:
        raise PermissionDenied("Tài khoản không hợp lệ.")
    if actor.role != UserRole.ADMIN:
        raise PermissionDenied("Chỉ quản trị viên mới có quyền thực hiện thao tác này.")


# ---------------------------------------------------------------------------
# MD075 & MD079: Khóa / Mở khóa tài khoản Sinh viên & Doanh nghiệp
# ---------------------------------------------------------------------------
@transaction.atomic
def toggle_user_lock(*, actor: User, target_user: User, lock: bool, reason: str) -> User:
    _ensure_admin(actor)
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Bắt buộc nhập lý do khi khóa hoặc mở khóa tài khoản."})
    if target_user.pk == actor.pk:
        raise ValidationError("Không thể tự khóa/mở khóa chính tài khoản của bạn.")
    if target_user.role == UserRole.ADMIN and not actor.is_superuser:
        raise PermissionDenied("Chỉ Superuser mới được thao tác trên tài khoản quản trị khác.")

    target_user = User.objects.select_for_update().get(pk=target_user.pk)
    old_status = target_user.status

    if lock:
        if target_user.status == UserStatus.LOCKED:
            raise ValidationError("Tài khoản này đã ở trạng thái bị khóa.")
        target_user.status = UserStatus.LOCKED
        target_user.is_active = False
        action = "LOCK_USER"
        notif_title = "Tài khoản của bạn đã bị tạm khóa"
        notif_body = f"Tài khoản đã bị quản trị viên khóa. Lý do: {reason}"
    else:
        if target_user.status != UserStatus.LOCKED:
            raise ValidationError("Tài khoản hiện không ở trạng thái bị khóa.")
        target_user.status = UserStatus.ACTIVE if target_user.verified_at else UserStatus.PENDING
        target_user.is_active = True
        action = "UNLOCK_USER"
        notif_title = "Tài khoản của bạn đã được mở khóa"
        notif_body = f"Tài khoản đã được kích hoạt lại. Ghi chú: {reason}"

    target_user.save(update_fields=["status", "is_active", "updated_at"])

    record_audit(
        actor=actor,
        action=action,
        target_type="accounts.User",
        target_id=target_user.pk,
        reason=reason,
        metadata={"role": target_user.role, "from_status": old_status, "to_status": target_user.status},
    )
    notify_user(target_user, notif_type="ACCOUNT_STATUS", title=notif_title, body=notif_body)
    return target_user


# ---------------------------------------------------------------------------
# MD076: Xác minh / Từ chối bằng cấp, chứng chỉ sinh viên
# ---------------------------------------------------------------------------
@transaction.atomic
def review_certificate(*, actor: User, certificate, decision: str, note: str = ""):
    _ensure_admin(actor)
    if decision not in ("VERIFIED", "REJECTED"):
        raise ValidationError("Quyết định xác minh phải là VERIFIED hoặc REJECTED.")
    note = (note or "").strip()
    if decision == "REJECTED" and not note:
        raise ValidationError({"note": "Bắt buộc nhập lý do khi từ chối bằng cấp/chứng chỉ."})

    cert_model = certificate.__class__
    cert = cert_model.objects.select_for_update().get(pk=certificate.pk)
    old_status = cert.status

    cert.status = decision
    cert.reviewed_by = actor
    cert.reviewed_at = timezone.now()
    cert.review_note = note
    cert.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])

    record_audit(
        actor=actor,
        action=f"CERTIFICATE_{decision}",
        target_type="students.Certificate",
        target_id=cert.pk,
        reason=note,
        metadata={"from_status": old_status, "to_status": decision, "cert_name": getattr(cert, "name", "")},
    )

    student_user = getattr(getattr(cert, "student", None), "user", None)
    if decision == "VERIFIED":
        notify_user(
            student_user,
            notif_type="CERTIFICATE_REVIEW",
            title="Chứng chỉ đã được xác minh",
            body=f"Bằng cấp/chứng chỉ '{getattr(cert, 'name', '')}' đã được quản trị viên xác thực.",
        )
    else:
        notify_user(
            student_user,
            notif_type="CERTIFICATE_REVIEW",
            title="Chứng chỉ bị từ chối xác minh",
            body=f"Bằng cấp/chứng chỉ '{getattr(cert, 'name', '')}' bị từ chối. Lý do: {note}",
        )
    return cert


# ---------------------------------------------------------------------------
# MD078: Xác thực / Từ chối tài khoản và pháp lý Doanh nghiệp
# ---------------------------------------------------------------------------
@transaction.atomic
def verify_company(*, actor: User, company, decision: str, note: str = ""):
    _ensure_admin(actor)
    if decision not in ("VERIFIED", "REJECTED"):
        raise ValidationError("Quyết định xác thực doanh nghiệp phải là VERIFIED hoặc REJECTED.")
    note = (note or "").strip()
    if decision == "REJECTED" and not note:
        raise ValidationError({"note": "Bắt buộc nhập lý do khi từ chối xác thực doanh nghiệp."})

    company_model = company.__class__
    comp = company_model.objects.select_for_update().get(pk=company.pk)
    old_status = comp.status

    comp.status = decision
    comp.save(update_fields=["status", "updated_at"])

    # Cập nhật đồng bộ các LegalDocument đang PENDING của doanh nghiệp này (nếu có)
    if hasattr(comp, "legal_documents"):
        comp.legal_documents.filter(status="PENDING").update(
            status=decision,
            reviewed_by=actor,
            reviewed_at=timezone.now(),
            review_note=note,
        )

    record_audit(
        actor=actor,
        action=f"COMPANY_{decision}",
        target_type="companies.CompanyProfile",
        target_id=comp.pk,
        reason=note,
        metadata={"from_status": old_status, "to_status": decision, "tax_code": getattr(comp, "tax_code", "")},
    )

    emp_user = getattr(comp, "user", None)
    if decision == "VERIFIED":
        notify_user(
            emp_user,
            notif_type="COMPANY_VERIFICATION",
            title="Hồ sơ doanh nghiệp đã được xác thực",
            body=f"Doanh nghiệp '{getattr(comp, 'name', '')}' đã được xác minh. Bạn có thể đăng tin học việc ngay bây giờ.",
        )
    else:
        notify_user(
            emp_user,
            notif_type="COMPANY_VERIFICATION",
            title="Hồ sơ pháp lý doanh nghiệp bị từ chối",
            body=f"Hồ sơ doanh nghiệp '{getattr(comp, 'name', '')}' chưa đạt yêu cầu xác thực. Lý do: {note}",
        )
    return comp


# ---------------------------------------------------------------------------
# MD081 & MD082: Tạo tài khoản quản trị & Phân quyền người dùng
# ---------------------------------------------------------------------------
@transaction.atomic
def create_admin_account(*, actor: User, email: str, password: str, phone: str | None = None, is_superuser: bool = False) -> User:
    _ensure_admin(actor)
    if is_superuser and not actor.is_superuser:
        raise PermissionDenied("Chỉ Superuser mới có quyền tạo tài khoản Superuser khác.")

    new_admin = User.objects.create_user(
        email=email,
        password=password,
        phone=phone or None,
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        is_staff=True,
        is_superuser=is_superuser,
        is_active=True,
        verified_at=timezone.now(),
    )
    record_audit(
        actor=actor,
        action="CREATE_ADMIN_ACCOUNT",
        target_type="accounts.User",
        target_id=new_admin.pk,
        reason="Tạo tài khoản quản trị mới",
        metadata={"is_superuser": is_superuser},
    )
    return new_admin


@transaction.atomic
def update_user_permissions(*, actor: User, target_user: User, group_ids: list[int], permission_ids: list[int]) -> User:
    _ensure_admin(actor)
    if target_user.pk == actor.pk:
        raise ValidationError("Không được phép tự thay đổi quyền hạn của chính mình (quy tắc chống tự nâng quyền).")
    if target_user.role != UserRole.ADMIN:
        raise ValidationError("Chỉ phân quyền chi tiết cho các tài khoản thuộc vai trò Quản trị viên.")
    if target_user.is_superuser and not actor.is_superuser:
        raise PermissionDenied("Không đủ quyền chỉnh sửa nhóm quyền của Superuser.")

    groups = list(Group.objects.filter(id__in=group_ids))
    perms = list(Permission.objects.filter(id__in=permission_ids))

    target_user.groups.set(groups)
    target_user.user_permissions.set(perms)

    record_audit(
        actor=actor,
        action="UPDATE_USER_PERMISSIONS",
        target_type="accounts.User",
        target_id=target_user.pk,
        reason="Cập nhật nhóm quyền / quyền hạn quản trị",
        metadata={"groups": [g.name for g in groups], "permission_count": len(perms)},
    )
    return target_user


# ---------------------------------------------------------------------------
# MD083, MD084, MD085: Kiểm duyệt tin học việc & Gỡ tin vi phạm
# ---------------------------------------------------------------------------
@transaction.atomic
def moderate_opportunity(*, actor: User, opportunity, decision: str, reason: str = ""):
    """
    decision:
      - 'PUBLISHED': Duyệt tin từ PENDING -> PUBLISHED (MD083)
      - 'REJECTED': Từ chối tin từ PENDING -> REJECTED (MD083)
      - 'REMOVED': Gỡ/ẩn tin vi phạm -> REMOVED (MD084, MD085)
    """
    _ensure_admin(actor)
    if decision not in ("PUBLISHED", "REJECTED", "REMOVED"):
        raise ValidationError("Quyết định kiểm duyệt tin không hợp lệ.")
    reason = (reason or "").strip()
    if decision in ("REJECTED", "REMOVED") and not reason:
        raise ValidationError({"reason": "Bắt buộc nhập lý do khi từ chối hoặc gỡ tin học việc."})

    opp_model = opportunity.__class__
    opp = opp_model.objects.select_for_update().get(pk=opportunity.pk)
    old_status = opp.status

    if decision in ("PUBLISHED", "REJECTED") and old_status != "PENDING":
        raise ValidationError(f"Chỉ có thể duyệt/từ chối tin đang ở trạng thái Chờ duyệt (hiện tại: {old_status}).")
    if decision == "REMOVED" and old_status == "REMOVED":
        raise ValidationError("Tin học việc này đã bị gỡ trước đó.")

    # Kiểm tra doanh nghiệp đã xác minh trước khi công khai tin
    if decision == "PUBLISHED":
        company_status = getattr(getattr(opp, "company", None), "status", None)
        if company_status != "VERIFIED":
            raise ValidationError("Không thể duyệt công khai tin của doanh nghiệp chưa được xác minh.")
        if hasattr(opp, "published_at") and not opp.published_at:
            opp.published_at = timezone.now()

    opp.status = decision
    update_fields = ["status", "updated_at"] if hasattr(opp, "updated_at") else ["status"]
    if decision == "PUBLISHED" and hasattr(opp, "published_at"):
        update_fields.append("published_at")
    opp.save(update_fields=update_fields)

    record_audit(
        actor=actor,
        action=f"OPPORTUNITY_{decision}",
        target_type="opportunities.Opportunity",
        target_id=opp.pk,
        reason=reason,
        metadata={"from_status": old_status, "to_status": decision, "title": getattr(opp, "title", "")},
    )

    emp_user = getattr(getattr(opp, "company", None), "user", None)
    if decision == "PUBLISHED":
        notify_user(
            emp_user,
            notif_type="OPPORTUNITY_MODERATION",
            title="Tin học việc đã được duyệt đăng",
            body=f"Tin '{getattr(opp, 'title', '')}' đã được kiểm duyệt và hiển thị công khai.",
        )
    elif decision == "REJECTED":
        notify_user(
            emp_user,
            notif_type="OPPORTUNITY_MODERATION",
            title="Tin học việc bị từ chối kiểm duyệt",
            body=f"Tin '{getattr(opp, 'title', '')}' chưa được duyệt. Lý do: {reason}",
        )
    else:
        notify_user(
            emp_user,
            notif_type="OPPORTUNITY_MODERATION",
            title="Tin học việc đã bị gỡ do vi phạm",
            body=f"Tin '{getattr(opp, 'title', '')}' đã bị quản trị viên gỡ khỏi hệ thống. Lý do: {reason}",
        )
    return opp


# ---------------------------------------------------------------------------
# MD077, MD080, MD086, MD087: Gửi và xử lý Báo cáo vi phạm
# ---------------------------------------------------------------------------
@transaction.atomic
def submit_report(
    *,
    reporter: User,
    title: str,
    reason: str,
    target_user: User | None = None,
    target_opportunity=None,
    evidence=None,
) -> Report:
    if not reporter or not reporter.is_authenticated or not reporter.is_active:
        raise PermissionDenied("Bạn cần đăng nhập bằng tài khoản hợp lệ để gửi báo cáo.")
    if reporter.role not in (UserRole.STUDENT, UserRole.EMPLOYER):
        raise PermissionDenied("Chỉ Sinh viên hoặc Doanh nghiệp mới được gửi báo cáo vi phạm.")

    if bool(target_user) == bool(target_opportunity):
        raise ValidationError("Báo cáo phải chỉ định chính xác một đối tượng (tài khoản hoặc tin học việc).")
    if target_user and target_user.pk == reporter.pk:
        raise ValidationError("Không thể tự gửi báo cáo vi phạm cho chính mình.")

    report = Report.objects.create(
        reporter=reporter,
        target_user=target_user,
        target_opportunity=target_opportunity,
        title=title.strip(),
        reason=reason.strip(),
        evidence=evidence,
        status=ReportStatus.OPEN,
    )
    record_audit(
        actor=reporter,
        action="SUBMIT_REPORT",
        target_type="moderation.Report",
        target_id=report.pk,
        reason=report.title,
        metadata={"target": report.target_label},
    )
    return report


@transaction.atomic
def resolve_report(*, actor: User, report: Report, status: str, resolution: str) -> Report:
    _ensure_admin(actor)
    if status not in (ReportStatus.IN_REVIEW, ReportStatus.RESOLVED, ReportStatus.REJECTED):
        raise ValidationError("Trạng thái xử lý báo cáo không hợp lệ.")
    resolution = (resolution or "").strip()
    if status in (ReportStatus.RESOLVED, ReportStatus.REJECTED) and not resolution:
        raise ValidationError({"resolution": "Bắt buộc nhập nội dung phản hồi kết quả xử lý báo cáo."})

    rep = Report.objects.select_for_update().get(pk=report.pk)
    old_status = rep.status

    rep.status = status
    rep.assigned_to = actor
    rep.resolution = resolution
    if status in (ReportStatus.RESOLVED, ReportStatus.REJECTED):
        rep.resolved_at = timezone.now()
    rep.save(update_fields=["status", "assigned_to", "resolution", "resolved_at", "updated_at"])

    record_audit(
        actor=actor,
        action=f"REPORT_{status}",
        target_type="moderation.Report",
        target_id=rep.pk,
        reason=resolution,
        metadata={"from_status": old_status, "to_status": status},
    )

    if status in (ReportStatus.RESOLVED, ReportStatus.REJECTED):
        notify_user(
            rep.reporter,
            notif_type="REPORT_RESOLUTION",
            title=f"Kết quả xử lý báo cáo vi phạm #{rep.pk}",
            body=f"Báo cáo '{rep.title}' của bạn đã được xử lý ({rep.get_status_display()}). Phản hồi: {resolution}",
        )
    return rep
