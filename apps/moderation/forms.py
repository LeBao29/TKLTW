from django import forms
from django.utils import timezone

from apps.accounts.admin_forms import PAGE_SIZES
from apps.accounts.forms import BootstrapFormMixin

from .services import NOTE_MAX, NOTE_MIN, REPORT_REASONS, REJECTED, VERIFIED
from .validators import validate_evidence_file


class ReviewDecisionForm(BootstrapFormMixin, forms.Form):
    decision = forms.ChoiceField(
        label="Quyết định", choices=[(VERIFIED, "Xác minh / chấp nhận"), (REJECTED, "Từ chối")], widget=forms.RadioSelect
    )
    note = forms.CharField(
        label="Ghi chú (bắt buộc khi từ chối)", required=False, max_length=NOTE_MAX, strip=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["decision"].widget.attrs["class"] = "form-check-input"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == REJECTED and len(cleaned.get("note", "")) < NOTE_MIN:
            self.add_error("note", f"Cần nêu lý do từ chối (ít nhất {NOTE_MIN} ký tự).")
        return cleaned


class ReviewFilterForm(BootstrapFormMixin, forms.Form):
    status = forms.ChoiceField(
        label="Trạng thái", required=False,
        choices=[("PENDING", "Chờ duyệt"), ("VERIFIED", "Đã xác minh"), ("REJECTED", "Đã từ chối"), ("ALL", "Tất cả")],
    )
    q = forms.CharField(label="Tìm kiếm", required=False, max_length=100)


class ReportForm(BootstrapFormMixin, forms.Form):
    reason_type = forms.ChoiceField(label="Lý do", choices=REPORT_REASONS)
    description = forms.CharField(
        label="Mô tả chi tiết", min_length=20, max_length=2000, strip=True, widget=forms.Textarea(attrs={"rows": 5}),
        error_messages={"min_length": "Mô tả cần ít nhất 20 ký tự."},
    )
    evidence = forms.FileField(
        label="Minh chứng (PDF/JPG/PNG, tối đa 5 MB)", required=False, validators=[validate_evidence_file]
    )

    def clean_evidence(self):
        evidence = self.cleaned_data.get("evidence")
        # DatabaseStorage limits individual stored files to 5 MiB in production.
        if evidence and evidence.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Tệp minh chứng vượt quá dung lượng tối đa 5 MB.")
        return evidence


# ---------------------------------------------------------------- tin học việc (MD031, 083–085)
from .opportunity_services import ALL_STATUSES, REASON_MAX, REASON_MIN, STATUS_LABELS  # noqa: E402
from .report_services import ACTIONS, REPLY_MAX, REPLY_MIN, RESOLUTION_MAX, RESOLUTION_MIN  # noqa: E402


def _reason_field(label, *, required=True, minimum=REASON_MIN, maximum=REASON_MAX):
    return forms.CharField(
        label=label, required=required, min_length=minimum if required else None, max_length=maximum, strip=True,
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"min_length": f"Cần ít nhất {minimum} ký tự."},
    )


class OpportunityFilterForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Tìm theo tiêu đề/doanh nghiệp", required=False, max_length=100)
    status = forms.ChoiceField(
        label="Trạng thái", required=False, choices=[("", "Tất cả")] + [(s, STATUS_LABELS[s]) for s in ALL_STATUSES]
    )
    created_from = forms.DateField(label="Tạo từ ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    created_to = forms.DateField(label="đến ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    per_page = forms.TypedChoiceField(
        label="Số dòng", required=False, coerce=int, empty_value=20, choices=[(n, str(n)) for n in PAGE_SIZES]
    )

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("created_from"), cleaned.get("created_to")
        if start and end and start > end:
            raise forms.ValidationError("Khoảng thời gian không hợp lệ: ngày bắt đầu sau ngày kết thúc.")
        return cleaned


class OpportunityReviewForm(BootstrapFormMixin, forms.Form):
    decision = forms.ChoiceField(
        label="Quyết định", choices=[("PUBLISHED", "Duyệt và công khai"), ("REJECTED", "Từ chối")], widget=forms.RadioSelect
    )
    reason = forms.CharField(
        label="Lý do (bắt buộc khi từ chối)", required=False, max_length=REASON_MAX, strip=True, widget=forms.Textarea(attrs={"rows": 3})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["decision"].widget.attrs["class"] = "form-check-input"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "REJECTED" and len(cleaned.get("reason", "")) < REASON_MIN:
            self.add_error("reason", f"Cần nêu lý do từ chối (ít nhất {REASON_MIN} ký tự).")
        return cleaned


class ContentCheckForm(BootstrapFormMixin, forms.Form):
    outcome = forms.ChoiceField(
        label="Hướng xử lý",
        choices=[("CLEAR", "Không vi phạm"), ("WARN", "Cảnh cáo doanh nghiệp"), ("REMOVE", "Gỡ tin")],
        widget=forms.RadioSelect,
    )
    reason = forms.CharField(
        label="Lý do (bắt buộc với cảnh cáo/gỡ tin)", required=False, max_length=REASON_MAX, strip=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["outcome"].widget.attrs["class"] = "form-check-input"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("outcome") in ("WARN", "REMOVE") and len(cleaned.get("reason", "")) < REASON_MIN:
            self.add_error("reason", f"Cần nêu lý do (ít nhất {REASON_MIN} ký tự).")
        return cleaned


class RemoveOpportunityForm(BootstrapFormMixin, forms.Form):
    reason = _reason_field("Lý do gỡ tin (bắt buộc)")


# ------------------------------------------------------------------ báo cáo (MD086, 087)
class ReportFilterForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Mã/tiêu đề/người gửi", required=False, max_length=100)
    status = forms.ChoiceField(
        label="Trạng thái", required=False,
        choices=[("", "Tất cả"), ("OPEN", "Mới"), ("IN_REVIEW", "Đang xử lý"), ("RESOLVED", "Đã xử lý"), ("REJECTED", "Không chấp nhận")],
    )
    kind = forms.ChoiceField(
        label="Đối tượng", required=False, choices=[("", "Tất cả"), ("user", "Tài khoản"), ("opportunity", "Tin học việc")]
    )


class ReportResolveForm(BootstrapFormMixin, forms.Form):
    decision = forms.ChoiceField(
        label="Kết luận", choices=[("RESOLVED", "Đã xử lý (báo cáo đúng)"), ("REJECTED", "Không chấp nhận")], widget=forms.RadioSelect
    )
    resolution = _reason_field("Nội dung xử lý (ghi chú nội bộ)", minimum=RESOLUTION_MIN, maximum=RESOLUTION_MAX)
    action = forms.ChoiceField(
        label="Hành động kèm theo", required=False,
        choices=[("NONE", "Không"), ("REMOVE_OPPORTUNITY", "Gỡ tin bị báo cáo"), ("LOCK_ACCOUNT", "Khóa tài khoản bị báo cáo")],
    )
    reply = forms.CharField(
        label="Phản hồi gửi người báo cáo (tùy chọn)", required=False, max_length=REPLY_MAX, strip=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["decision"].widget.attrs["class"] = "form-check-input"

    def clean(self):
        cleaned = super().clean()
        cleaned["action"] = cleaned.get("action") or "NONE"
        if cleaned.get("reply") and len(cleaned["reply"]) < REPLY_MIN:
            self.add_error("reply", f"Phản hồi cần ít nhất {REPLY_MIN} ký tự.")
        return cleaned


class ReportReplyForm(BootstrapFormMixin, forms.Form):
    body = _reason_field("Nội dung phản hồi", minimum=REPLY_MIN, maximum=REPLY_MAX)
