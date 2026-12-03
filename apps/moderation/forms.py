from django import forms
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

from apps.accounts.models import User, UserRole
from apps.accounts.validators import validate_password_strength
from .models import Report, ReportStatus
from .validators import validate_evidence_file


class LockUserForm(forms.Form):
    reason = forms.CharField(
        label="Lý do thực hiện",
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Nhập rõ lý do khóa/mở khóa tài khoản..."}),
        min_length=5,
        max_length=500,
    )


class ReviewDecisionForm(forms.Form):
    DECISIONS = [
        ("VERIFIED", "Xác thực hợp lệ"),
        ("REJECTED", "Từ chối"),
    ]
    decision = forms.ChoiceField(label="Quyết định", choices=DECISIONS, widget=forms.RadioSelect)
    note = forms.CharField(
        label="Ghi chú / Lý do (bắt buộc nếu từ chối)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Nhập ghi chú kiểm duyệt hoặc lý do từ chối..."}),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "REJECTED" and not (cleaned.get("note") or "").strip():
            self.add_error("note", "Bắt buộc nhập lý do khi từ chối.")
        return cleaned


class OpportunityModerationForm(forms.Form):
    DECISIONS = [
        ("PUBLISHED", "Duyệt đăng công khai"),
        ("REJECTED", "Từ chối tin (yêu cầu chỉnh sửa)"),
        ("REMOVED", "Gỡ tin vi phạm"),
    ]
    decision = forms.ChoiceField(label="Hành động kiểm duyệt", choices=DECISIONS, widget=forms.RadioSelect)
    reason = forms.CharField(
        label="Lý do (bắt buộc nếu từ chối hoặc gỡ tin)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Nhập lý do từ chối hoặc gỡ tin..."}),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") in ("REJECTED", "REMOVED") and not (cleaned.get("reason") or "").strip():
            self.add_error("reason", "Vui lòng nhập lý do khi từ chối hoặc gỡ tin học việc.")
        return cleaned


class ReportSubmitForm(forms.ModelForm):
    target_type = forms.ChoiceField(
        label="Loại đối tượng vi phạm",
        choices=[("USER", "Tài khoản (Sinh viên / Doanh nghiệp)"), ("OPPORTUNITY", "Tin học việc")],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    target_user_id = forms.IntegerField(
        label="ID Tài khoản bị báo cáo",
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Nhập ID người dùng..."}),
    )
    target_opportunity_id = forms.IntegerField(
        label="ID Tin học việc bị báo cáo",
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Nhập ID tin học việc..."}),
    )

    class Meta:
        model = Report
        fields = ["title", "reason", "evidence"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "Tóm tắt nội dung vi phạm..."}),
            "reason": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Mô tả chi tiết hành vi vi phạm..."}),
            "evidence": forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".pdf,.jpg,.jpeg,.png"}),
        }

    def clean_evidence(self):
        f = self.cleaned_data.get("evidence")
        validate_evidence_file(f)
        return f

    def clean(self):
        cleaned = super().clean()
        t_type = cleaned.get("target_type")
        u_id = cleaned.get("target_user_id")
        o_id = cleaned.get("target_opportunity_id")

        if t_type == "USER":
            if not u_id:
                self.add_error("target_user_id", "Vui lòng nhập ID tài khoản bị báo cáo.")
            else:
                user = User.objects.filter(pk=u_id).first()
                if not user:
                    self.add_error("target_user_id", "Không tìm thấy tài khoản với ID này.")
                else:
                    cleaned["resolved_target_user"] = user
            cleaned["resolved_target_opportunity"] = None
        elif t_type == "OPPORTUNITY":
            if not o_id:
                self.add_error("target_opportunity_id", "Vui lòng nhập ID tin học việc bị báo cáo.")
            else:
                try:
                    opp_model = apps.get_model("opportunities", "Opportunity")
                    opp = opp_model.objects.filter(pk=o_id).first()
                except LookupError:
                    opp = None
                if not opp:
                    self.add_error("target_opportunity_id", "Không tìm thấy tin học việc với ID này.")
                else:
                    cleaned["resolved_target_opportunity"] = opp
            cleaned["resolved_target_user"] = None
        return cleaned


class ResolveReportForm(forms.Form):
    status = forms.ChoiceField(
        label="Trạng thái xử lý",
        choices=[
            (ReportStatus.IN_REVIEW, "Đang xem xét"),
            (ReportStatus.RESOLVED, "Đã xử lý (xác nhận vi phạm)"),
            (ReportStatus.REJECTED, "Từ chối báo cáo (không đủ căn cứ)"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    resolution = forms.CharField(
        label="Phản hồi kết quả xử lý",
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control", "placeholder": "Nhập nội dung xử lý và phản hồi cho người gửi..."}),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") in (ReportStatus.RESOLVED, ReportStatus.REJECTED) and not (cleaned.get("resolution") or "").strip():
            self.add_error("resolution", "Bắt buộc nhập nội dung phản hồi khi kết thúc xử lý báo cáo.")
        return cleaned


class CreateAdminAccountForm(forms.Form):
    email = forms.EmailField(
        label="Email quản trị viên",
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "admin.moi@interndn.vn"}),
    )
    phone = forms.CharField(
        label="Số điện thoại (tùy chọn)",
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0905xxxxxx"}),
    )
    password = forms.CharField(
        label="Mật khẩu khởi tạo",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )
    confirm_password = forms.CharField(
        label="Xác nhận mật khẩu",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )
    is_superuser = forms.BooleanField(
        label="Cấp quyền Superuser (toàn quyền hệ thống)",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email này đã tồn tại trong hệ thống.")
        return email

    def clean_password(self):
        pwd = self.cleaned_data["password"]
        validate_password_strength(pwd)
        return pwd

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password") and cleaned.get("password") != cleaned.get("confirm_password"):
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        return cleaned


class UserPermissionForm(forms.Form):
    groups = forms.ModelMultipleChoiceField(
        label="Nhóm vai trò (Django Groups)",
        queryset=Group.objects.all().order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    permissions = forms.ModelMultipleChoiceField(
        label="Quyền hạn chi tiết (Permissions)",
        queryset=Permission.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        app_labels = ["accounts", "students", "companies", "catalogs", "opportunities", "moderation", "dashboard"]
        cts = ContentType.objects.filter(app_label__in=app_labels)
        self.fields["permissions"].queryset = Permission.objects.filter(content_type__in=cts).select_related("content_type")
