"""MD086 (tiếp nhận và xử lý báo cáo) và MD087 (phản hồi kết quả cho người gửi).

Vòng đời báo cáo: OPEN → IN_REVIEW (tiếp nhận, gán người xử lý) → RESOLVED | REJECTED. Chỉ người đang xử lý
(hoặc siêu quản trị) được kết luận. ``resolution`` là ghi chú nội bộ; ``ReportReply`` là nội dung người gửi nhìn thấy.
"""
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.admin_services import AdminActionError, change_account_status, notify_status_change, require_permission
from apps.accounts.audit import log_event
from apps.accounts.models import UserRole

from .models import Report, ReportReply, ReportStatus
from .opportunity_services import Outbox, remove_opportunity

PERM = "moderation.handle_report"
ACTIONS = ("NONE", "REMOVE_OPPORTUNITY", "LOCK_ACCOUNT")
RESOLUTION_MIN, RESOLUTION_MAX = 10, 1000
REPLY_MIN, REPLY_MAX = 10, 1000


def _text(value, *, label, minimum, maximum):
    value = (value or "").strip()
    if len(value) < minimum:
        raise AdminActionError(f"{label} cần ít nhất {minimum} ký tự.", "invalid")
    if len(value) > maximum:
        raise AdminActionError(f"{label} tối đa {maximum} ký tự.", "invalid")
    return value


def _lock(report_id):
    report = (
        Report.objects.select_for_update(of=("self",)).select_related("reporter", "target_user", "target_opportunity").filter(pk=report_id).first()
    )
    if report is None:
        raise AdminActionError("Không tìm thấy báo cáo.", "not_found")
    return report


def _reporter_url(report) -> str:
    return reverse("moderation:my-report-detail", args=[report.pk])


def take_report(*, actor, report_id, request=None) -> Report:
    """Tiếp nhận: OPEN → IN_REVIEW, gán cho người thao tác."""
    require_permission(actor, PERM)
    outbox = Outbox()
    with transaction.atomic():
        report = _lock(report_id)
        if report.status != ReportStatus.OPEN:
            raise AdminActionError("Báo cáo đã được tiếp nhận hoặc xử lý. Hãy tải lại trang.", "conflict")
        report.status, report.assigned_to = ReportStatus.IN_REVIEW, actor
        report.save(update_fields=["status", "assigned_to", "updated_at"])
        log_event("report_taken", actor=actor, target=report, request=request, previous_status="OPEN")
        outbox.add(report.reporter, "REPORT_IN_REVIEW", "Báo cáo đang được xử lý", f"Báo cáo {report.code} đã được tiếp nhận.", _reporter_url(report))
    outbox.flush()
    return report


def resolve_report(*, actor, report_id, decision, resolution, action="NONE", reply="", request=None) -> Report:
    """Kết luận: IN_REVIEW → RESOLVED/REJECTED; có thể kèm gỡ tin hoặc khóa tài khoản trong cùng giao dịch."""
    require_permission(actor, PERM)
    if decision not in (ReportStatus.RESOLVED, ReportStatus.REJECTED):
        raise AdminActionError("Quyết định không hợp lệ.", "invalid")
    if action not in ACTIONS or (decision == ReportStatus.REJECTED and action != "NONE"):
        raise AdminActionError("Hướng xử lý kèm theo không hợp lệ.", "invalid")
    resolution = _text(resolution, label="Nội dung xử lý", minimum=RESOLUTION_MIN, maximum=RESOLUTION_MAX)
    reply = (reply or "").strip()
    if reply:
        reply = _text(reply, label="Phản hồi", minimum=REPLY_MIN, maximum=REPLY_MAX)

    outbox, lock_result = Outbox(), None
    with transaction.atomic():
        report = _lock(report_id)
        if report.status != ReportStatus.IN_REVIEW:
            raise AdminActionError("Báo cáo không ở trạng thái đang xử lý. Hãy tải lại trang.", "conflict")
        if report.assigned_to_id != actor.pk and not actor.is_superuser:
            raise AdminActionError("Chỉ người đang xử lý báo cáo này mới được kết luận.", "forbidden")

        if action == "REMOVE_OPPORTUNITY":
            if report.target_opportunity_id is None:
                raise AdminActionError("Báo cáo này không nhắm tới một tin học việc.", "invalid")
            remove_opportunity(actor=actor, opportunity_id=report.target_opportunity_id, reason=resolution,
                               request=request, report=report, _outbox=outbox)
        elif action == "LOCK_ACCOUNT":
            target = report.target_user
            if target is None or target.role not in (UserRole.STUDENT, UserRole.EMPLOYER):
                raise AdminActionError("Báo cáo này không nhắm tới tài khoản có thể khóa.", "invalid")
            lock_result = change_account_status(actor=actor, target_id=target.pk, role=target.role, action="lock",
                                                reason=resolution, request=request, notify=False, report_id=report.pk)

        previous = report.status
        report.status, report.resolution, report.resolved_at = decision, resolution, timezone.now()
        report.save(update_fields=["status", "resolution", "resolved_at", "updated_at"])
        if reply:
            ReportReply.objects.create(report=report, author=actor, body=reply)
        log_event(f"report_{decision.lower()}", actor=actor, target=report, request=request, reason=resolution,
                  previous_status=previous, linked_action=action, replied=bool(reply))
        body = f"Báo cáo {report.code} đã được xử lý." if decision == ReportStatus.RESOLVED else f"Báo cáo {report.code} không được chấp nhận."
        outbox.add(report.reporter, "REPORT_RESOLVED", "Kết quả xử lý báo cáo", body + (f" Phản hồi: {reply}" if reply else ""), _reporter_url(report))
    outbox.flush()
    if lock_result is not None:
        notify_status_change(lock_result, "lock", resolution)
    return report


def reply_to_report(*, actor, report_id, body, request=None) -> ReportReply:
    """MD087: gửi phản hồi cho người báo cáo sau khi báo cáo đã có kết luận."""
    require_permission(actor, PERM)
    body = _text(body, label="Phản hồi", minimum=REPLY_MIN, maximum=REPLY_MAX)
    outbox = Outbox()
    with transaction.atomic():
        report = _lock(report_id)
        if report.status not in (ReportStatus.RESOLVED, ReportStatus.REJECTED):
            raise AdminActionError("Chỉ phản hồi được khi báo cáo đã có kết luận.", "invalid")
        reply = ReportReply.objects.create(report=report, author=actor, body=body)
        log_event("report_replied", actor=actor, target=report, request=request, reply_id=reply.pk)
        outbox.add(report.reporter, "REPORT_REPLY", "Phản hồi báo cáo", f"Báo cáo {report.code}: {body}", _reporter_url(report))
    outbox.flush()
    return reply
