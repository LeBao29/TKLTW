"""Cấu hình của app accounts, đọc từ django.conf.settings với giá trị mặc định theo báo cáo.

Dùng hàm (không dùng hằng số cấp module) để ``override_settings`` trong test có hiệu lực.
"""
from django.conf import settings

BACKEND_PATH = "apps.accounts.backends.EmailOrPhoneBackend"
OTP_LENGTH = 6
OTP_ATTEMPTS_CAP = 5

DEFAULT_ROLE_HOME_URL_NAMES = {
    "STUDENT": "students:dashboard",
    "EMPLOYER": "companies:dashboard",
    "ADMIN": "dashboard:overview",
}


def _get(name, default):
    return getattr(settings, name, default)


def otp_ttl_seconds() -> int:
    """OTP có hạn 5 phút (MD001–003, ghi chú ràng buộc)."""
    return int(_get("ACCOUNTS_OTP_TTL_SECONDS", 300))


def otp_max_attempts() -> int:
    """Tối đa 5 lần thử trên mỗi mã."""
    return max(1, min(OTP_ATTEMPTS_CAP, int(_get("ACCOUNTS_OTP_MAX_ATTEMPTS", OTP_ATTEMPTS_CAP))))


def otp_resend_cooldown() -> int:
    return int(_get("ACCOUNTS_OTP_RESEND_COOLDOWN_SECONDS", 60))


def otp_max_per_hour() -> int:
    return int(_get("ACCOUNTS_OTP_MAX_PER_HOUR", 5))


def login_max_failures() -> int:
    return int(_get("ACCOUNTS_LOGIN_MAX_FAILURES", 5))


def login_window_seconds() -> int:
    return int(_get("ACCOUNTS_LOGIN_WINDOW_SECONDS", 900))


def register_max_per_hour_per_ip() -> int:
    return int(_get("ACCOUNTS_REGISTER_MAX_PER_HOUR_PER_IP", 10))


def otp_request_max_per_hour_per_ip() -> int:
    return int(_get("ACCOUNTS_OTP_REQUEST_MAX_PER_HOUR_PER_IP", 20))


def admin_login_otp_required() -> bool:
    """MD019: 'kèm OTP nếu bật'."""
    return bool(_get("ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED", False))


def change_password_otp_required() -> bool:
    """MD006: 'kèm OTP nếu bật'."""
    return bool(_get("ACCOUNTS_CHANGE_PASSWORD_OTP_REQUIRED", False))


def role_home_url_names() -> dict:
    merged = dict(DEFAULT_ROLE_HOME_URL_NAMES)
    merged.update(_get("ACCOUNTS_ROLE_HOME_URL_NAMES", {}))
    return merged
