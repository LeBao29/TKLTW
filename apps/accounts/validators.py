import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

PHONE_RE = re.compile(r"^(?:0|84|\+84)([35789]\d{8})$")
TAX_CODE_RE = re.compile(r"^\d{10}(?:-\d{3})?$")


def normalize_email(raw: str) -> str:
    """Chuẩn hóa email: bỏ khoảng trắng, về chữ thường (khớp CheckConstraint email = lower(email))."""
    return (raw or "").strip().lower()


def normalize_phone(raw: str) -> str:
    """Đưa số điện thoại di động Việt Nam về dạng 0xxxxxxxxx; ném ValidationError nếu sai định dạng."""
    cleaned = re.sub(r"[\s.\-()]", "", raw or "")
    match = PHONE_RE.match(cleaned)
    if not match:
        raise ValidationError("Số điện thoại không hợp lệ (ví dụ: 0912345678 hoặc +84912345678).", code="invalid_phone")
    return "0" + match.group(1)


def normalize_tax_code(raw: str) -> str:
    return re.sub(r"\s", "", raw or "")


def validate_tax_code(value: str) -> None:
    if not TAX_CODE_RE.match(value or ""):
        raise ValidationError("Mã số thuế gồm 10 chữ số (hoặc 10 số kèm -XXX cho đơn vị phụ thuộc).", code="invalid_tax_code")


class PasswordStrengthValidator:
    """Độ mạnh mật khẩu theo FR-01/FR-06: tối thiểu 8 ký tự, có cả chữ và số."""

    min_length = 8

    def validate(self, password, user=None):
        errors = []
        if len(password) < self.min_length:
            errors.append(ValidationError(f"Mật khẩu phải có ít nhất {self.min_length} ký tự.", code="password_too_short"))
        if not re.search(r"[A-Za-z]", password):
            errors.append(ValidationError("Mật khẩu phải chứa ít nhất một chữ cái.", code="password_no_letter"))
        if not re.search(r"\d", password):
            errors.append(ValidationError("Mật khẩu phải chứa ít nhất một chữ số.", code="password_no_digit"))
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return "Tối thiểu 8 ký tự, gồm cả chữ và số."


def validate_new_password(password, user=None) -> list:
    """Chạy luật độ mạnh của accounts + AUTH_PASSWORD_VALIDATORS; trả danh sách lỗi (đã khử trùng lặp)."""
    messages = []
    try:
        PasswordStrengthValidator().validate(password, user)
    except ValidationError as exc:
        messages.extend(exc.messages)
    try:
        validate_password(password, user)
    except ValidationError as exc:
        messages.extend(exc.messages)
    return list(dict.fromkeys(messages))
