"""MD031 (theo dõi), MD083 (duyệt/từ chối), MD084 (kiểm duyệt nội dung), MD085 (gỡ tin vi phạm).

Vòng đời tin (ROADMAP mục 6.2): DRAFT → PENDING → PUBLISHED | REJECTED; PUBLISHED ↔ PAUSED; … → CLOSED/EXPIRED;
quản trị viên chỉ được: PENDING → PUBLISHED/REJECTED và PUBLISHED/PAUSED → REMOVED. Tin có lịch sử không bị xóa cứng.
Tin thuộc app ``opportunities`` (Huy) nên được truy cập qua ``apps.get_model``.
"""
import logging
from datetime import date, datetime

from django.apps import apps
from django.db import transaction
from django.utils import timezone

from apps.accounts.admin_services import AdminActionError, require_permission
from apps.accounts.audit import log_event
from apps.accounts.models import UserStatus

from . import content_rules
from .models import ModerationKind, ModerationOutcome, ModerationRecord, Report
from .notify import notify
from .services import get_model

logger = logging.getLogger(__name__)

DRAFT, PENDING, PUBLISHED, REJECTED = "DRAFT", "PENDING", "PUBLISHED", "REJECTED"
PAUSED, CLOSED, EXPIRED, REMOVED = "PAUSED", "CLOSED", "EXPIRED", "REMOVED"
ALL_STATUSES = [DRAFT, PENDING, PUBLISHED, REJECTED, PAUSED, CLOSED, EXPIRED, REMOVED]
STATUS_LABELS = {
    DRAFT: "Bản nháp", PENDING: "Chờ duyệt", PUBLISHED: "Đang đăng", REJECTED: "Bị từ chối",
    PAUSED: "Tạm dừng", CLOSED: "Đã đóng", EXPIRED: "Hết hạn", REMOVED: "Đã gỡ",
}
REMOVABLE = (PUBLISHED, PAUSED)
CHECKABLE = (PENDING, PUBLISHED, PAUSED)
REASON_MIN, REASON_MAX = 10, 500

PERM_MONITOR = "moderation.monitor_opportunities"
PERM_REVIEW = "moderation.review_opportunity"
PERM_MODERATE = "moderation.moderate_content"


def opportunity_model():
    return get_model("opportunities", "Opportunity")


def clean_reason(reason, *, required=True) -> str:
    reason = (reason or "").strip()
    if len(reason) > REASON_MAX:
        raise AdminActionError(f"Lý do tối đa {REASON_MAX} ký tự.", "invalid")
    if required and len(reason) < REASON_MIN:
        raise AdminActionError(f"Cần nêu lý do (ít nhất {REASON_MIN} ký tự).", "invalid")
    return reason


class Outbox:
    """Gom thông báo, chỉ gửi sau khi giao dịch đã commit để không báo cho thao tác bị hoàn tác."""

    def __init__(self):
        self.items = []

    def add(self, recipient, type, title, body, target_url=None):
        self.items.append((recipient, type, title, body, target_url))

    def flush(self):
        for item in self.items:
            notify(*item)
        self.items.clear()


# ------------------------------------------------------------------- MD031
def _to_date(value):
    if isinstance(value, datetime):
        return timezone.localtime(value).date() if timezone.is_aware(value) else value.date()
    return value if isinstance(value, date) else None


def is_publicly_visible(opportunity) -> bool:
    """Công khai khi: PUBLISHED, còn hạn, doanh nghiệp VERIFIED và tài khoản ACTIVE."""
    company = opportunity.company
    deadline = _to_date(getattr(opportunity, "deadline", None))
    return bool(
        opportunity.status == PUBLISHED
        and (deadline is None or deadline >= timezone.localdate())
        and company.status == "VERIFIED"
        and company.user.status == UserStatus.ACTIVE
    )


def public_queryset(qs=None, today=None):
    """Tin công khai dạng queryset — CÙNG định nghĩa với ``is_publicly_visible`` (thống kê/tìm kiếm dùng chung)."""
    from django.db.models import Q

    qs = qs if qs is not None else opportunity_model().objects.all()
    today = today or timezone.localdate()
    return qs.filter(status=PUBLISHED, company__status="VERIFIED", company__user__status=UserStatus.ACTIVE).filter(
        Q(deadline__isnull=True) | Q(deadline__gte=today)
    )


def status_counts() -> dict:
    from django.db.models import Count

    rows = opportunity_model().objects.values_list("status").annotate(n=Count("pk"))
    counts = {status: 0 for status in ALL_STATUSES}
    counts.update(dict(rows))
    return counts


def queue_counts() -> dict:
    """Số việc đang chờ cho dashboard admin: tin chờ duyệt, doanh nghiệp/bằng cấp chờ xác minh, báo cáo mới."""
    def pending(app_label, model):
        try:
            return apps.get_model(app_label, model).objects.filter(status=PENDING).count()
        except LookupError:
            return 0

    return {
        "opportunities_pending": opportunity_model().objects.filter(status=PENDING).count(),
        "companies_pending": pending("companies", "CompanyProfile"),
        "certificates_pending": pending("students", "Certificate"),
        "reports_open": Report.objects.filter(status="OPEN").count(),
    }


def completeness_problems(opportunity) -> list:
    """Điều kiện bắt buộc trước khi công khai (IPO MD083). Các app chưa cài thì bỏ qua phần kiểm tra đó."""
    problems = []
    for field, label in (("title", "tiêu đề"), ("description", "mô tả"), ("location", "địa điểm"), ("mode", "hình thức")):
        if not str(getattr(opportunity, field, "") or "").strip():
            problems.append(f"Thiếu {label}.")
    if hasattr(opportunity, "position_id") and opportunity.position_id is None:
        problems.append("Thiếu vị trí học việc.")
    deadline = _to_date(getattr(opportunity, "deadline", None))
    if deadline is None:
        problems.append("Thiếu hạn đăng.")
    elif deadline < timezone.localdate():
        problems.append("Hạn đăng đã qua.")
    for app_label, model, label in (
        ("opportunities", "OpportunityRequirement", "yêu cầu kỹ năng"),
        ("schedules", "WorkSchedule", "lịch học việc"),
    ):
        try:
            related = apps.get_model(app_label, model)
        except LookupError:
            continue
        if not related.objects.filter(opportunity=opportunity).exists():
            problems.append(f"Thiếu {label}.")
    company = opportunity.company
    if company.status != "VERIFIED":
        problems.append("Doanh nghiệp chưa được xác thực.")
    if company.user.status != UserStatus.ACTIVE:
        problems.append("Tài khoản doanh nghiệp không ở trạng thái hoạt động.")
    return problems


# --------------------------------------------------------------- nội bộ dùng chung
def _lock(opportunity_id):
    opp = opportunity_model().objects.select_for_update().select_related("company__user").filter(pk=opportunity_id).first()
    if opp is None:
        raise AdminActionError("Không tìm thấy tin học việc.", "not_found")
    return opp


def _record(*, opp, kind, outcome, from_status, reason, actor, report=None, flags=()):
    return ModerationRecord.objects.create(
        opportunity=opp, kind=kind, outcome=outcome, from_status=from_status, to_status=opp.status,
        reason=reason, actor=actor, report=report, flags=[f.as_dict() for f in flags],
    )


def _conflict(opp, expected):
    label = " hoặc ".join(STATUS_LABELS[s] for s in expected)
    return AdminActionError(
        f"Tin đang ở trạng thái “{STATUS_LABELS.get(opp.status, opp.status)}”, không còn {label}. Hãy tải lại trang.", "conflict"
    )


# ------------------------------------------------------------------- MD083
def review_opportunity(*, actor, opportunity_id, decision, reason="", request=None):
    """PENDING → PUBLISHED (duyệt) hoặc REJECTED (từ chối, bắt buộc lý do)."""
    require_permission(actor, PERM_REVIEW)
    if decision not in (PUBLISHED, REJECTED):
        raise AdminActionError("Quyết định không hợp lệ.", "invalid")
    reason = clean_reason(reason, required=decision == REJECTED)
    outbox = Outbox()
    with transaction.atomic():
        opp = _lock(opportunity_id)
        if opp.status != PENDING:
            raise _conflict(opp, [PENDING])
        if decision == PUBLISHED:
            problems = completeness_problems(opp)
            if problems:
                raise AdminActionError("Chưa thể duyệt: " + " ".join(problems), "invalid")
        flags = content_rules.scan_opportunity(opp)
        previous = opp.status
        opp.status = decision
        fields = ["status", "updated_at"]
        if decision == PUBLISHED:
            opp.published_at = timezone.now()
            fields.append("published_at")
        opp.save(update_fields=fields)
        outcome = ModerationOutcome.APPROVED if decision == PUBLISHED else ModerationOutcome.REJECTED
        _record(opp=opp, kind=ModerationKind.REVIEW, outcome=outcome, from_status=previous, reason=reason, actor=actor, flags=flags)
        log_event(f"opportunity_{outcome.value.lower()}", actor=actor, target=opp, request=request, reason=reason,
                  previous_status=previous, new_status=opp.status, flag_count=len(flags))
        if decision == PUBLISHED:
            outbox.add(opp.company.user, "OPPORTUNITY_APPROVED", "Tin học việc đã được duyệt", f"Tin “{opp.title}” đã được công khai.")
        else:
            outbox.add(opp.company.user, "OPPORTUNITY_REJECTED", "Tin học việc bị từ chối",
                       f"Tin “{opp.title}” chưa được duyệt. Lý do: {reason}. Hãy chỉnh sửa và gửi duyệt lại.")
    outbox.flush()
    return opp


# ------------------------------------------------------------------- MD085
def _remove_locked(*, actor, opp, reason, request, outbox, report=None, kind=ModerationKind.REMOVAL):
    if opp.status not in REMOVABLE:
        raise _conflict(opp, list(REMOVABLE))
    previous = opp.status
    opp.status = REMOVED
    opp.save(update_fields=["status", "updated_at"])
    _record(opp=opp, kind=kind, outcome=ModerationOutcome.REMOVED, from_status=previous, reason=reason, actor=actor, report=report,
            flags=content_rules.scan_opportunity(opp))
    log_event("opportunity_removed", actor=actor, target=opp, request=request, reason=reason, previous_status=previous,
              report_id=getattr(report, "pk", None))
    outbox.add(opp.company.user, "OPPORTUNITY_REMOVED", "Tin học việc bị gỡ", f"Tin “{opp.title}” đã bị gỡ do vi phạm. Lý do: {reason}")


def remove_opportunity(*, actor, opportunity_id, reason, request=None, report=None, _outbox=None):
    """PUBLISHED/PAUSED → REMOVED. Không xóa dữ liệu; đơn ứng tuyển và lịch sử được giữ nguyên."""
    require_permission(actor, PERM_MODERATE)
    reason = clean_reason(reason)
    outbox = _outbox if _outbox is not None else Outbox()
    with transaction.atomic():
        opp = _lock(opportunity_id)
        _remove_locked(actor=actor, opp=opp, reason=reason, request=request, outbox=outbox, report=report)
    if _outbox is None:
        outbox.flush()
    return opp


# ------------------------------------------------------------------- MD084
CHECK_OUTCOMES = {"CLEAR": ModerationOutcome.CLEAR, "WARN": ModerationOutcome.WARNED, "REMOVE": ModerationOutcome.REMOVED}


def check_content(*, actor, opportunity_id, outcome, reason="", request=None, report=None):
    """Quản trị viên kết luận sau khi xem nội dung và dấu hiệu tự động: không vi phạm / cảnh cáo / gỡ tin."""
    require_permission(actor, PERM_MODERATE)
    if outcome not in CHECK_OUTCOMES:
        raise AdminActionError("Hướng xử lý không hợp lệ.", "invalid")
    reason = clean_reason(reason, required=outcome != "CLEAR")
    outbox = Outbox()
    with transaction.atomic():
        opp = _lock(opportunity_id)
        if outcome == "REMOVE":
            if opp.status == PENDING:
                raise AdminActionError("Tin đang chờ duyệt: hãy từ chối tin thay vì gỡ.", "invalid")
            _remove_locked(actor=actor, opp=opp, reason=reason, request=request, outbox=outbox, report=report,
                           kind=ModerationKind.CONTENT_CHECK)
        else:
            if opp.status not in CHECKABLE:
                raise _conflict(opp, list(CHECKABLE))
            flags = content_rules.scan_opportunity(opp)
            _record(opp=opp, kind=ModerationKind.CONTENT_CHECK, outcome=CHECK_OUTCOMES[outcome], from_status=opp.status,
                    reason=reason, actor=actor, report=report, flags=flags)
            log_event(f"content_check_{outcome.lower()}", actor=actor, target=opp, request=request, reason=reason,
                      flag_count=len(flags))
            if outcome == "WARN":
                outbox.add(opp.company.user, "OPPORTUNITY_WARNING", "Cảnh báo nội dung tin học việc",
                           f"Tin “{opp.title}” có dấu hiệu vi phạm quy định. Lý do: {reason}. Hãy chỉnh sửa nội dung.")
    outbox.flush()
    return opp
