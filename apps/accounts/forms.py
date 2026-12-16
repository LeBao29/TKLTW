import logging
import re

from django import forms
from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError

from . import conf, throttle
from .audit import log_event
from .models import User, UserRole, UserStatus
from .services import diagnose_login_failure
from .validators import (
    normalize_email,
    normalize_phone,
    normalize_tax_code,
    validate_new_password,
    validate_tax_code,
)

GENERIC_LOGIN_ERROR = "Email/số điện thoại hoặc mật khẩu không đúng."


class BootstrapFormMixin:
    """Gắn class Bootstrap 5 cho widget; template accounts/_field.html chỉ hiển thị."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css = "form-check-input" if isinstance(widget, forms.CheckboxInput) else (
                "form-select" if isinstance(widget, forms.Select) else "form-control"
            )
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class OtpCodeField(forms.CharField):
    def __init__(self, **kwargs):
        kwargs.setdefault("label", "Mã xác thực (OTP)")
        kwargs.setdefault("max_length", 12)
        kwargs.setdefault(
            "widget",
            forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "placeholder": "6 chữ số"}),
        )
        super().__init__(**kwargs)

    def clean(self, value):
        value = re.sub(r"\s", "", super().clean(value) or "")
        if not re.fullmatch(r"\d{%d}" % conf.OTP_LENGTH, value):
            raise ValidationError(f"Mã xác thực gồm {conf.OTP_LENGTH} chữ số.", code="invalid_code")
        return value


# ----------------------------------------------------------------------- Đăng ký
class BaseRegistrationForm(BootstrapFormMixin, forms.Form):
    email = forms.EmailField(label="Email", max_length=254, help_text="Bắt buộc để nhận OTP xác thực tài khoản.", widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    phone = forms.CharField(
        label="Số điện thoại", required=False, max_length=20,
        help_text="Không bắt buộc. Có thể dùng để đăng nhập sau khi xác thực email; không gửi OTP SMS.",
        widget=forms.TextInput(attrs={"autocomplete": "tel"})
    )
    password1 = forms.CharField(
        label="Mật khẩu", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    password2 = forms.CharField(
        label="Xác nhận mật khẩu", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    accept_terms = forms.BooleanField(
        label="Tôi đồng ý với điều khoản sử dụng", error_messages={"required": "Bạn cần đồng ý điều khoản sử dụng."}
    )

    role: str = ""
    profile_fields: tuple = ()

    def clean_email(self):
        email = normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email=email).exists():
            raise ValidationError("Email này đã được sử dụng.", code="duplicate_email")
        return email

    def clean_phone(self):
        raw = self.cleaned_data.get("phone", "")
        if not raw:
            return ""
        phone = normalize_phone(raw)
        if User.objects.filter(phone=phone).exists():
            raise ValidationError("Số điện thoại này đã được sử dụng.", code="duplicate_phone")
        return phone

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Mật khẩu xác nhận không khớp.")
        elif p1:
            candidate = User(email=cleaned.get("email") or "")
            for message in validate_new_password(p1, candidate):
                self.add_error("password1", message)
        return cleaned

    def get_profile(self) -> dict:
        return {name: self.cleaned_data.get(name) for name in self.profile_fields}


class StudentRegistrationForm(BaseRegistrationForm):
    """MD001. Trường/ngành là văn bản tạm thời; đổi sang ModelChoiceField khi catalogs có School/Major."""

    role = UserRole.STUDENT
    profile_fields = ("full_name", "school", "major", "study_year")

    full_name = forms.CharField(label="Họ và tên", max_length=150)
    school = forms.CharField(label="Trường", max_length=150)
    major = forms.CharField(label="Ngành", max_length=150)
    study_year = forms.IntegerField(label="Năm học", min_value=1, max_value=8)

    field_order = ["full_name", "email", "phone", "school", "major", "study_year", "password1", "password2", "accept_terms"]


class EmployerRegistrationForm(BaseRegistrationForm):
    """MD015."""

    role = UserRole.EMPLOYER
    profile_fields = ("company_name", "tax_code", "contact_name", "contact_title", "field", "address")

    company_name = forms.CharField(label="Tên doanh nghiệp", max_length=150)
    tax_code = forms.CharField(label="Mã số thuế", max_length=20)
    contact_name = forms.CharField(label="Người liên hệ", max_length=150)
    contact_title = forms.CharField(label="Chức vụ", max_length=150, required=False)
    field = forms.CharField(label="Lĩnh vực", max_length=150)
    address = forms.CharField(label="Địa chỉ", max_length=255)

    field_order = [
        "company_name", "tax_code", "field", "address", "contact_name", "contact_title",
        "email", "phone", "password1", "password2", "accept_terms",
    ]

    def clean_tax_code(self):
        value = normalize_tax_code(self.cleaned_data["tax_code"])
        validate_tax_code(value)
        return value

    def get_profile(self) -> dict:
        profile = super().get_profile()
        profile["contact_email"] = self.cleaned_data.get("email", "")
        profile["contact_phone"] = self.cleaned_data.get("phone", "")
        return profile


# ------------------------------------------------------------------------ OTP
class VerifyEmailForm(BootstrapFormMixin, forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    code = OtpCodeField()


class EmailOnlyForm(BootstrapFormMixin, forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email"}))


class OtpOnlyForm(BootstrapFormMixin, forms.Form):
    code = OtpCodeField()


# ------------------------------------------------------------------- Đăng nhập
class BaseLoginForm(BootstrapFormMixin, forms.Form):
    identifier = forms.CharField(
        label="Email / Số điện thoại",
        max_length=254,
        widget=forms.TextInput(attrs={"autocomplete": "username", "placeholder": "Nhập thông tin tài khoản"}),
    )
    password = forms.CharField(
        label="Mật khẩu", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )

    log_scope = "login"

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None  # tài khoản đã xác thực hợp lệ
        self.blocked_user = None  # đúng mật khẩu nhưng PENDING/LOCKED
        super().__init__(*args, **kwargs)

    # Hook cho lớp con
    def role_allowed(self, user) -> bool:
        return True

    def _throttle_ident(self, identifier: str) -> str:
        return f"{throttle.client_ip(self.request)}|{identifier.strip().lower()}"

    def clean(self):
        cleaned = super().clean()
        identifier, password = cleaned.get("identifier"), cleaned.get("password")
        if not identifier or not password:
            return cleaned
        ident_key = self._throttle_ident(identifier)
        if throttle.is_blocked(self.log_scope, ident_key, conf.login_max_failures()):
            log_event("login_throttled", request=self.request, level=logging.WARNING, scope=self.log_scope)
            raise ValidationError(
                "Bạn đã nhập sai quá nhiều lần. Vui lòng thử lại sau ít phút.", code="throttled"
            )

        user = authenticate(self.request, username=identifier, password=password)
        if user is not None:
            if not self.role_allowed(user):
                # Sai cổng đăng nhập: không lộ thông tin vai trò, tính là một lần thất bại.
                self._fail(ident_key, "role_mismatch", user)
                raise ValidationError(GENERIC_LOGIN_ERROR, code="invalid_login")
            self.user = user
            throttle.reset(self.log_scope, ident_key)
            return cleaned

        blocked = diagnose_login_failure(identifier, password)
        if blocked is not None and self.role_allowed(blocked):
            self.blocked_user = blocked
            log_event("login_denied_status", target=blocked, request=self.request, level=logging.WARNING, status=blocked.status)
            if blocked.status == UserStatus.LOCKED:
                raise ValidationError(
                    "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên để được hỗ trợ.", code="locked"
                )
            raise ValidationError(
                "Tài khoản chưa được xác thực. Hãy nhập mã OTP đã gửi tới email của bạn.", code="pending"
            )
        self._fail(ident_key, "bad_credentials", blocked)
        raise ValidationError(GENERIC_LOGIN_ERROR, code="invalid_login")

    def _fail(self, ident_key, reason, user=None):
        throttle.hit(self.log_scope, ident_key, conf.login_window_seconds())
        log_event("login_failed", target=user, request=self.request, level=logging.WARNING, reason_code=reason, scope=self.log_scope)


class LoginForm(BaseLoginForm):
    """MD003: cổng đăng nhập Sinh viên / Doanh nghiệp (Admin dùng cổng riêng)."""

    role = forms.ChoiceField(
        choices=[(UserRole.STUDENT, "Sinh viên"), (UserRole.EMPLOYER, "Doanh nghiệp")],
        initial=UserRole.STUDENT,
        widget=forms.HiddenInput,
    )

    def role_allowed(self, user) -> bool:
        return user.role == self.cleaned_data.get("role", UserRole.STUDENT) and user.role != UserRole.ADMIN


class AdminLoginForm(BaseLoginForm):
    """MD019: chỉ vai trò ADMIN."""

    log_scope = "admin_login"

    def role_allowed(self, user) -> bool:
        return user.role == UserRole.ADMIN


# --------------------------------------------------------------------- Mật khẩu
class ForgotPasswordForm(BootstrapFormMixin, forms.Form):
    identifier = forms.CharField(label="Email / Số điện thoại", max_length=254)


class ResetPasswordForm(BootstrapFormMixin, forms.Form):
    identifier = forms.CharField(label="Email / Số điện thoại", max_length=254)
    code = OtpCodeField()
    new_password1 = forms.CharField(
        label="Mật khẩu mới", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    new_password2 = forms.CharField(
        label="Xác nhận mật khẩu mới", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("new_password1"), cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", "Mật khẩu xác nhận không khớp.")
        elif p1:
            user = User.objects.get_by_identifier(cleaned.get("identifier", ""))
            for message in validate_new_password(p1, user):
                self.add_error("new_password1", message)
        return cleaned


class ChangePasswordForm(BootstrapFormMixin, forms.Form):
    """MD006. OTP chỉ bắt buộc khi ACCOUNTS_CHANGE_PASSWORD_OTP_REQUIRED=True."""

    old_password = forms.CharField(
        label="Mật khẩu hiện tại", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )
    new_password1 = forms.CharField(
        label="Mật khẩu mới", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    new_password2 = forms.CharField(
        label="Xác nhận mật khẩu mới", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def __init__(self, user, *args, require_otp=False, **kwargs):
        self.user = user
        self.require_otp = require_otp
        super().__init__(*args, **kwargs)
        if require_otp:
            self.fields["code"] = OtpCodeField()
            self.fields["code"].widget.attrs["class"] = "form-control"

    def clean_old_password(self):
        old = self.cleaned_data["old_password"]
        if not self.user.check_password(old):
            raise ValidationError("Mật khẩu hiện tại không đúng.", code="wrong_old_password")
        return old

    def clean(self):
        cleaned = super().clean()
        p1, p2, old = cleaned.get("new_password1"), cleaned.get("new_password2"), cleaned.get("old_password")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", "Mật khẩu xác nhận không khớp.")
        elif p1:
            if old and p1 == old:
                self.add_error("new_password1", "Mật khẩu mới phải khác mật khẩu hiện tại.")
            else:
                for message in validate_new_password(p1, self.user):
                    self.add_error("new_password1", message)
        return cleaned
