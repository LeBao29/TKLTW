"""Nghiệp vụ MD076 (xác minh bằng cấp), MD078 (xác thực doanh nghiệp), MD077 (gửi báo cáo vi phạm).

students/companies thuộc Gia Bảo nên được truy cập qua ``apps.get_model`` theo data dictionary ROADMAP 6.1
(Certificate, LegalDocument, CompanyProfile: status PENDING/VERIFIED/REJECTED, reviewed_by, reviewed_at, review_note).
"""
import logging
from datetime import timedelta

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone
from django.urls import reverse

from apps.accounts.admin_services import AdminActionError, require_permission
from apps.accounts.audit import log_event
from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.validators import validate_tax_code

from .models import Report, ReportStatus
from .notify import notify
from .validators import has_allowed_extension

logger = logging.getLogger(__name__)

PENDING, VERIFIED, REJECTED = "PENDING", "VERIFIED", "REJECTED"
NOTE_MIN, NOTE_MAX = 10, 500
MAX_REPORTS_PER_DAY = 5

REPORT_REASONS = [
    ("scam", "Lừa đảo / yêu cầu đóng phí"),
    ("false_info", "Thông tin sai sự thật"),
    ("harassment", "Quấy rối / thái độ không phù hợp"),
    ("illegal", "Nội dung vi phạm pháp luật"),
    ("other", "Lý do khác"),
]
REPORT_REASON_LABELS = dict(REPORT_REASONS)
REPORTABLE_ROLES = {UserRole.STUDENT: {UserRole.EMPLOYER}, UserRole.EMPLOYER: {UserRole.STUDENT}}


def get_model(app_label, name):
    try:
        return apps.get_model(app_label, name)
    except LookupError as exc:
        raise ImproperlyConfigured(f"Cần cài đặt app '{app_label}' (model {name}) để dùng chức năng này.") from exc


def _clean_note(decision, note):
    note = (note or "").strip()
    if len(note) > NOTE_MAX:
        raise AdminActionError(f"Ghi chú tối đa {NOTE_MAX} ký tự.", "invalid")
    if decision == REJECTED and len(note) < NOTE_MIN:
        raise AdminActionError(f"Cần nêu lý do từ chối (ít nhất {NOTE_MIN} ký tự).", "invalid")
    return note


def _check_decision(decision):
    if decision not in (VERIFIED, REJECTED):
        raise AdminActionError("Quyết định không hợp lệ.", "invalid")


def _file_ok(filefield) -> bool:
    """Có tệp, đúng định dạng PDF/JPG/PNG và còn tồn tại trong kho lưu trữ."""
    return bool(filefield) and has_allowed_extension(filefield.name) and filefield.storage.exists(filefield.name)


# ----------------------------------------------------------------------- MD076
def review_certificate(*, actor, certificate_id, decision, note="", request=None):
    require_permission(actor, "moderation.verify_certificate")
    _check_decision(decision)
    note = _clean_note(decision, note)
    Certificate = get_model("students", "Certificate")
    with transaction.atomic():
        cert = Certificate.objects.select_for_update().select_related("student__user").filter(pk=certificate_id).first()
        if cert is None:
            raise AdminActionError("Không tìm thấy bằng cấp/chứng chỉ.", "not_found")
        if cert.status != PENDING:
            raise AdminActionError("Hồ sơ này đã được xử lý hoặc không còn chờ xác minh. Hãy tải lại trang.", "conflict")
        if decision == VERIFIED and not _file_ok(cert.evidence):
            raise AdminActionError("Không thể xác minh: thiếu tệp minh chứng hợp lệ (PDF/JPG/PNG).", "invalid")
        previous = cert.status
        cert.status, cert.reviewed_by, cert.reviewed_at, cert.review_note = decision, actor, timezone.now(), note
        cert.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
        log_event(
            f"certificate_{decision.lower()}", actor=actor, target=cert, request=request, reason=note,
            previous_status=previous, student_id=cert.student_id,
        )
    verb = "đã được xác minh" if decision == VERIFIED else "bị từ chối"
    notify(
        cert.student.user, "CERTIFICATE_REVIEWED", f"Chứng chỉ {verb}",
        f"“{cert.name}” {verb}." + (f" Lý do: {note}" if decision == REJECTED else ""),
    )
    return cert


# ----------------------------------------------------------------------- MD078
def latest_legal_document(company):
    LegalDocument = get_model("companies", "LegalDocument")
    return LegalDocument.objects.filter(company=company).order_by("-created_at", "-pk").first()


def review_company(*, actor, company_id, decision, note="", request=None):
    """Xác thực/từ chối doanh nghiệp: cập nhật CompanyProfile và hồ sơ pháp lý mới nhất trong một giao dịch."""
    require_permission(actor, "moderation.verify_company")
    _check_decision(decision)
    note = _clean_note(decision, note)
    CompanyProfile = get_model("companies", "CompanyProfile")
    with transaction.atomic():
        company = CompanyProfile.objects.select_for_update().select_related("user").filter(pk=company_id).first()
        if company is None:
            raise AdminActionError("Không tìm thấy doanh nghiệp.", "not_found")
        if company.status != PENDING:
            raise AdminActionError("Doanh nghiệp này đã được xử lý hoặc không còn chờ duyệt. Hãy tải lại trang.", "conflict")
        document = latest_legal_document(company)
        if decision == VERIFIED:
            if company.user.status != UserStatus.ACTIVE:
                raise AdminActionError("Tài khoản doanh nghiệp chưa xác thực email hoặc đang bị khóa.", "invalid")
            try:
                validate_tax_code(company.tax_code)
            except Exception as exc:  # ValidationError
                raise AdminActionError("Mã số thuế không hợp lệ.", "invalid") from exc
            if document is None or not _file_ok(document.file):
                raise AdminActionError("Thiếu giấy tờ pháp lý đúng định dạng (PDF/JPG/PNG).", "invalid")
        previous, now = company.status, timezone.now()
        company.status = decision
        company.save(update_fields=["status", "updated_at"])
        if document is not None:
            document.status, document.reviewed_by, document.reviewed_at, document.review_note = decision, actor, now, note
            document.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
        log_event(
            f"company_{decision.lower()}", actor=actor, target=company, request=request, reason=note,
            previous_status=previous, tax_code=company.tax_code,
        )
    verb = "đã được xác thực" if decision == VERIFIED else "bị từ chối xác thực"
    notify(
        company.user, "COMPANY_REVIEWED", f"Doanh nghiệp {verb}",
        f"Hồ sơ doanh nghiệp {company.name} {verb}." + (f" Lý do: {note}" if decision == REJECTED else ""),
    )
    return company


# ----------------------------------------------------------------------- MD077
def display_name(user) -> str:
    """Tên hiển thị tối thiểu để người báo cáo nhận ra đối tượng (không lộ email/SĐT)."""
    for app_label, model, attr in (("companies", "CompanyProfile", "name"), ("students", "StudentProfile", "full_name")):
        try:
            obj = apps.get_model(app_label, model).objects.filter(user=user).first()
        except LookupError:
            continue
        if obj is not None:
            return getattr(obj, attr)
    return f"Tài khoản #{user.pk}"


def submit_report(*, reporter, reason_type, description, target_user=None, target_opportunity=None,
                  evidence=None, request=None) -> Report:
    if (target_user is None) == (target_opportunity is None):
        raise AdminActionError("Cần chọn đúng một đối tượng bị báo cáo.", "invalid")
    if reason_type not in REPORT_REASON_LABELS:
        raise AdminActionError("Lý do báo cáo không hợp lệ.", "invalid")
    description = (description or "").strip()
    if len(description) < 20:
        raise AdminActionError("Mô tả cần ít nhất 20 ký tự để quản trị viên xử lý.", "invalid")
    if not (reporter.is_authenticated and reporter.can_login and reporter.role in REPORTABLE_ROLES):
        raise AdminActionError("Bạn không có quyền gửi báo cáo.", "forbidden")
    if target_opportunity is not None:
        if reporter.role != UserRole.STUDENT:
            raise AdminActionError("Chỉ sinh viên được báo cáo tin tuyển dụng.", "forbidden")
        if getattr(target_opportunity, "status", None) in ("DRAFT", "PENDING", "REJECTED"):
            raise AdminActionError("Tin không tồn tại hoặc chưa được công khai.", "invalid")
    if target_user is not None:
        if target_user.pk == reporter.pk:
            raise AdminActionError("Bạn không thể báo cáo chính mình.", "invalid")
        if target_user.role not in REPORTABLE_ROLES[reporter.role] or target_user.status != UserStatus.ACTIVE:
            raise AdminActionError("Đối tượng này không thể được báo cáo.", "invalid")

    with transaction.atomic():
        User.objects.select_for_update().get(pk=reporter.pk)  # tuần tự hóa kiểm tra trùng/hạn mức của cùng người gửi
        since = timezone.now() - timedelta(days=1)
        if Report.objects.filter(reporter=reporter, created_at__gte=since).count() >= MAX_REPORTS_PER_DAY:
            raise AdminActionError("Bạn đã gửi quá nhiều báo cáo hôm nay. Vui lòng thử lại sau.", "invalid")
        duplicate = Report.objects.filter(
            reporter=reporter, target_user=target_user, target_opportunity=target_opportunity,
            status__in=[ReportStatus.OPEN, ReportStatus.IN_REVIEW],
        )
        if duplicate.exists():
            raise AdminActionError("Bạn đã gửi báo cáo về đối tượng này và báo cáo vẫn đang được xử lý.", "invalid")
        report = Report.objects.create(
            reporter=reporter, target_user=target_user, target_opportunity=target_opportunity,
            title=REPORT_REASON_LABELS[reason_type], reason=description, evidence=evidence or None,
        )
        log_event(
            "report_submitted", actor=reporter, target=report, request=request,
            target_kind="user" if target_user is not None else "opportunity", reason_type=reason_type,
        )
    notify(reporter, "REPORT_RECEIVED", "Đã ghi nhận báo cáo", f"Báo cáo {report.code} đã được tiếp nhận và sẽ được xử lý.",
           target_url=reverse("moderation:my-report-detail", args=[report.pk]))
    # Only administrators who can handle reports receive the incoming-work alert.
    for admin in User.objects.filter(role=UserRole.ADMIN, is_active=True, status=UserStatus.ACTIVE):
        if admin.has_perm("moderation.handle_report"):
            notify(admin, "REPORT_RECEIVED", "Có báo cáo vi phạm mới",
                   f"Báo cáo {report.code} đang chờ xử lý.",
                   target_url=reverse("moderation:report-detail", args=[report.pk]))
    return report
