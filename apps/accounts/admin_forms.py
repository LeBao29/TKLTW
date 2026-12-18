from django import forms
from django.contrib.auth.models import Group

from . import rbac
from .admin_services import REASON_MAX, REASON_MIN
from .forms import BootstrapFormMixin
from .models import User, UserStatus
from .validators import normalize_email, normalize_phone

PAGE_SIZES = (10, 20, 50)  # giới hạn kích thước trang (IPO)


class AccountFilterForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Tìm theo tên/email/SĐT", required=False, max_length=100)
    status = forms.ChoiceField(
        label="Trạng thái", required=False, choices=[("", "Tất cả")] + list(UserStatus.choices)
    )
    per_page = forms.TypedChoiceField(
        label="Số dòng", required=False, coerce=int, empty_value=20, choices=[(n, str(n)) for n in PAGE_SIZES]
    )


class AccountStatusForm(BootstrapFormMixin, forms.Form):
    reason = forms.CharField(
        label="Lý do (bắt buộc)",
        min_length=REASON_MIN,
        max_length=REASON_MAX,
        strip=True,
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"min_length": f"Lý do cần ít nhất {REASON_MIN} ký tự."},
    )


class AdminCreateForm(BootstrapFormMixin, forms.Form):
    email = forms.EmailField(label="Email", max_length=254)
    phone = forms.CharField(label="Số điện thoại", required=False, max_length=20)
    groups = forms.ModelMultipleChoiceField(
        label="Vai trò (nhóm quyền)", queryset=Group.objects.none(), widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        allowed = rbac.grantable_codes(actor)
        ids = [g.pk for g in Group.objects.all() if rbac.group_is_managed(g) and rbac.group_codes(g) <= allowed]
        self.fields["groups"].queryset = Group.objects.filter(pk__in=ids).order_by("name")
        self.fields["groups"].widget.attrs["class"] = "form-check-input"

    def clean_email(self):
        email = normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email này đã được sử dụng.")
        return email

    def clean_phone(self):
        raw = self.cleaned_data.get("phone", "")
        if not raw:
            return ""
        phone = normalize_phone(raw)
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError("Số điện thoại này đã được sử dụng.")
        return phone


def _permission_choices(codes):
    return [(c, rbac.LABELS[c]) for c in rbac.existing_managed_codes() if c in codes]


class GroupPermissionsForm(BootstrapFormMixin, forms.Form):
    permissions = forms.MultipleChoiceField(
        label="Quyền của nhóm", required=False, widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, group, actor, **kwargs):
        super().__init__(*args, **kwargs)
        current = rbac.group_codes(group) & set(rbac.LABELS)
        self.fields["permissions"].choices = _permission_choices(rbac.grantable_codes(actor) | current)
        self.fields["permissions"].widget.attrs["class"] = "form-check-input"
        self.initial["permissions"] = sorted(current)


class UserAccessForm(BootstrapFormMixin, forms.Form):
    groups = forms.ModelMultipleChoiceField(
        label="Nhóm quyền", queryset=Group.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )
    permissions = forms.MultipleChoiceField(
        label="Quyền riêng", required=False, widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, target, actor, **kwargs):
        super().__init__(*args, **kwargs)
        allowed = rbac.grantable_codes(actor)
        current_groups = rbac.user_group_ids(target)
        ids = [
            g.pk for g in Group.objects.all()
            if g.pk in current_groups or (rbac.group_is_managed(g) and rbac.group_codes(g) <= allowed)
        ]
        self.fields["groups"].queryset = Group.objects.filter(pk__in=ids).order_by("name")
        current = rbac.user_direct_codes(target)
        self.fields["permissions"].choices = _permission_choices(allowed | current)
        for name in ("groups", "permissions"):
            self.fields[name].widget.attrs["class"] = "form-check-input"
        self.initial["groups"] = sorted(current_groups)
        self.initial["permissions"] = sorted(current)
