"""Nghiệp vụ tài khoản: đăng ký, OTP, xác thực, quên/đổi mật khẩu (MD001, 002, 003, 006, 015, 019).

View chỉ điều phối; mọi quy tắc OTP/trạng thái nằm ở đây để test độc lập.
"""
import logging
import math
import secrets
from dataclasses import dataclass
from datetime import timedelta
from enum import Enum

from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from . import conf
from .audit import log_event
from .models import OtpPurpose, User, UserRole, UserStatus, VerificationToken
from .signals import user_registered
from .validators import normalize_email

logger = logging.getLogger(__name__)

PURPOSE_LABELS = {
    OtpPurpose.REGISTER: "xác thực tài khoản InternDN",
    OtpPurpose.PASSWORD_RESET: "khôi phục mật khẩu InternDN",
    OtpPurpose.LOGIN_2FA: "đăng nhập trang quản trị InternDN",
    OtpPurpose.CHANGE_PASSWORD: "xác nhận đổi mật khẩu InternDN",
}


# --------------------------------------------------------------------------- OTP
class VerifyStatus(Enum):
    OK = "ok"
    INVALID = "invalid"  # sai mã, còn lượt thử
    EXPIRED = "expired"
    EXHAUSTED = "exhausted"  # quá số lần thử
    NOT_FOUND = "not_found"  # không có mã đang hiệu lực (hoặc không có tài khoản)
    LOCKED = "locked"
    ALREADY_ACTIVE = "already_active"


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    remaining_attempts: int | None = None

    @property
    def ok(self) -> bool:
        return self.status is VerifyStatus.OK


class OtpRateLimited(Exception):
    def __init__(self, retry_after: int):
        super().__init__(f"Vui lòng thử lại sau {retry_after} giây.")
        self.retry_after = retry_after


def generate_code() -> str:
    return f"{secrets.randbelow(10 ** conf.OTP_LENGTH):0{conf.OTP_LENGTH}d}"


def hash_code(user_id, purpose, code: str) -> str:
    return salted_hmac("accounts.otp", f"{user_id}:{purpose}:{code}", algorithm="sha256").hexdigest()


@transaction.atomic
def issue_otp(user, purpose, *, now=None):
    """Cấp OTP mới, vô hiệu hóa mã cũ cùng mục đích. Trả (token, mã_gốc); mã gốc chỉ dùng để gửi đi."""
    now = now or timezone.now()
    User.objects.select_for_update().get(pk=user.pk)  # tuần tự hóa các yêu cầu đồng thời của cùng tài khoản
    recent = VerificationToken.objects.filter(
        user=user, purpose=purpose, created_at__gte=now - timedelta(hours=1)
    )
    last = recent.order_by("-created_at").first()
    if last is not None:
        elapsed = (now - last.created_at).total_seconds()
        if elapsed < conf.otp_resend_cooldown():
            raise OtpRateLimited(math.ceil(conf.otp_resend_cooldown() - elapsed))
    if recent.count() >= conf.otp_max_per_hour():
        oldest = recent.order_by("created_at").first()
        wait = (oldest.created_at + timedelta(hours=1) - now).total_seconds()
        raise OtpRateLimited(max(1, math.ceil(wait)))

    VerificationToken.objects.filter(
        user=user, purpose=purpose, used_at__isnull=True, expires_at__gt=now
    ).update(expires_at=now)

    code = generate_code()
    token = VerificationToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_code(user.pk, purpose, code),
        expires_at=now + timedelta(seconds=conf.otp_ttl_seconds()),
    )
    return token, code


@transaction.atomic
def verify_otp(user, purpose, code, *, now=None) -> VerifyResult:
    """Đối chiếu OTP. Không ném ngoại lệ trong giao dịch để số lần thử sai luôn được lưu."""
    now = now or timezone.now()
    token = (
        VerificationToken.objects.select_for_update()
        .filter(user=user, purpose=purpose, used_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if token is None:
        return VerifyResult(VerifyStatus.NOT_FOUND)
    if token.expires_at <= now:
        return VerifyResult(VerifyStatus.EXPIRED)
    max_attempts = conf.otp_max_attempts()
    if token.attempts >= max_attempts:
        return VerifyResult(VerifyStatus.EXHAUSTED, 0)

    if not constant_time_compare(token.token_hash, hash_code(user.pk, purpose, (code or "").strip())):
        token.attempts += 1
        token.save(update_fields=["attempts", "updated_at"])
        remaining = max(0, max_attempts - token.attempts)
        if remaining == 0:
            return VerifyResult(VerifyStatus.EXHAUSTED, 0)
        return VerifyResult(VerifyStatus.INVALID, remaining)

    token.used_at = now
    token.save(update_fields=["used_at", "updated_at"])
    return VerifyResult(VerifyStatus.OK)


def send_otp_email(user, code, purpose) -> None:
    """Điểm duy nhất gửi OTP. Kênh thực tế (email/SMS) chưa chốt (ROADMAP mục 11) -> đổi tại đây."""
    context = {
        "code": code,
        "minutes": conf.otp_ttl_seconds() // 60,
        "purpose_label": PURPOSE_LABELS.get(purpose, "xác thực"),
    }
    subject = render_to_string("accounts/email/otp_subject.txt", context).strip()
    body = render_to_string("accounts/email/otp.txt", context)
    send_mail(subject, body, None, [user.email], fail_silently=False)


def deliver_otp(user, code, purpose, *, request=None) -> bool:
    try:
        send_otp_email(user, code, purpose)
    except Exception:  # noqa: BLE001 - lỗi SMTP không được làm mất tài khoản; người dùng có thể gửi lại
        logger.exception("Gửi OTP thất bại user=%s purpose=%s", user.pk, purpose)
        log_event("otp_delivery_failed", target=user, request=request, level=logging.ERROR, purpose=str(purpose))
        return False
    return True


# --------------------------------------------------------------------- Đăng ký
class RegistrationError(Exception):
    def __init__(self, errors: dict):
        super().__init__("Đăng ký không thành công.")
        self.errors = errors  # {field | "__all__": [messages]}


@dataclass(frozen=True)
class RegistrationResult:
    user: User
    email_sent: bool


def register_account(*, role, email, password, phone=None, profile=None, request=None) -> RegistrationResult:
    """MD001 (sinh viên) và MD015 (doanh nghiệp): tạo tài khoản PENDING + OTP trong một giao dịch."""
    if role not in (UserRole.STUDENT, UserRole.EMPLOYER):
        raise ValueError("Chỉ sinh viên và doanh nghiệp được tự đăng ký; admin do hệ thống tạo.")
    profile = dict(profile or {})
    email = normalize_email(email)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=email, password=password, phone=phone or None, role=role, status=UserStatus.PENDING
            )
            user_registered.send(sender=User, user=user, role=role, profile=profile)
            _token, code = issue_otp(user, OtpPurpose.REGISTER)
    except ValidationError as exc:
        errors = exc.message_dict if hasattr(exc, "error_dict") else {"__all__": exc.messages}
        log_event("register_rejected", request=request, level=logging.WARNING, role=str(role), reason_code="validation")
        raise RegistrationError(errors) from exc
    except IntegrityError as exc:
        errors = _duplicate_errors(email, phone)
        log_event("register_rejected", request=request, level=logging.WARNING, role=str(role), reason_code="duplicate")
        raise RegistrationError(errors) from exc

    email_sent = deliver_otp(user, code, OtpPurpose.REGISTER, request=request)
    log_event("register", actor=user, target=user, request=request, role=str(role), email_sent=email_sent)
    return RegistrationResult(user=user, email_sent=email_sent)


def _duplicate_errors(email, phone) -> dict:
    if User.objects.filter(email=email).exists():
        return {"email": ["Email này đã được sử dụng."]}
    if phone and User.objects.filter(phone=phone).exists():
        return {"phone": ["Số điện thoại này đã được sử dụng."]}
    return {"__all__": ["Không thể tạo tài khoản, vui lòng thử lại."]}


# ------------------------------------------------------------------ Xác thực OTP
def verify_registration(*, email, code, request=None):
    """MD002: xác thực email/OTP, chuyển PENDING -> ACTIVE. Trả (VerifyResult, user|None)."""
    user = User.objects.filter(email=normalize_email(email)).first()
    if user is None:
        return VerifyResult(VerifyStatus.NOT_FOUND), None
    if user.status == UserStatus.LOCKED:
        log_event("verify_denied_locked", target=user, request=request, level=logging.WARNING)
        return VerifyResult(VerifyStatus.LOCKED), user
    if user.status == UserStatus.ACTIVE:
        return VerifyResult(VerifyStatus.ALREADY_ACTIVE), user

    with transaction.atomic():
        result = verify_otp(user, OtpPurpose.REGISTER, code)
        if result.ok:
            locked_user = User.objects.select_for_update().get(pk=user.pk)
            locked_user.status = UserStatus.ACTIVE
            locked_user.verified_at = timezone.now()
            locked_user.save(update_fields=["status", "verified_at", "updated_at"])
            user = locked_user
    log_event(
        "verify_success" if result.ok else "verify_failed",
        target=user,
        request=request,
        level=logging.INFO if result.ok else logging.WARNING,
        result=result.status.value,
    )
    return result, user


def resend_registration_otp(*, email, request=None) -> None:
    """Gửi lại OTP cho tài khoản PENDING. Luôn im lặng với trường hợp khác để không lộ tài khoản."""
    user = User.objects.filter(email=normalize_email(email), status=UserStatus.PENDING).first()
    if user is None:
        return
    try:
        _token, code = issue_otp(user, OtpPurpose.REGISTER)
    except OtpRateLimited as exc:
        log_event("otp_rate_limited", target=user, request=request, level=logging.WARNING, retry_after=exc.retry_after)
        raise
    deliver_otp(user, code, OtpPurpose.REGISTER, request=request)
    log_event("otp_resent", target=user, request=request, purpose="REGISTER")


# --------------------------------------------------------------- Đăng nhập
def diagnose_login_failure(identifier, password):
    """Sau khi authenticate() thất bại: trả User nếu mật khẩu ĐÚNG nhưng tài khoản bị chặn (PENDING/LOCKED)."""
    user = User.objects.get_by_identifier(identifier)
    if user is not None and user.check_password(password):
        return user
    return None


def start_admin_otp(user, *, request=None) -> bool:
    """MD019 khi bật OTP: cấp mã LOGIN_2FA; ném OtpRateLimited nếu gửi quá dày."""
    _token, code = issue_otp(user, OtpPurpose.LOGIN_2FA)
    sent = deliver_otp(user, code, OtpPurpose.LOGIN_2FA, request=request)
    log_event("admin_otp_sent", target=user, request=request, email_sent=sent)
    return sent


# ----------------------------------------------------------- Mật khẩu (MD003/006/019)
def request_password_reset(*, identifier, request=None) -> None:
    """Luôn trả về như nhau (không lộ tài khoản có tồn tại hay không). Chỉ tài khoản ACTIVE nhận mã."""
    user = User.objects.get_by_identifier(identifier)
    if user is None or not user.can_login:
        log_event("password_reset_ignored", target=user, request=request, level=logging.WARNING)
        return
    try:
        _token, code = issue_otp(user, OtpPurpose.PASSWORD_RESET)
    except OtpRateLimited as exc:
        log_event("otp_rate_limited", target=user, request=request, level=logging.WARNING, retry_after=exc.retry_after)
        return
    deliver_otp(user, code, OtpPurpose.PASSWORD_RESET, request=request)
    log_event("password_reset_requested", target=user, request=request)


def reset_password(*, identifier, code, new_password, request=None) -> VerifyResult:
    user = User.objects.get_by_identifier(identifier)
    if user is None or not user.can_login:
        return VerifyResult(VerifyStatus.NOT_FOUND)
    with transaction.atomic():
        result = verify_otp(user, OtpPurpose.PASSWORD_RESET, code)
        if result.ok:
            user.set_password(new_password)
            user.save(update_fields=["password", "updated_at"])
    log_event(
        "password_reset_success" if result.ok else "password_reset_failed",
        target=user,
        request=request,
        level=logging.INFO if result.ok else logging.WARNING,
        result=result.status.value,
    )
    return result


def send_change_password_otp(user, *, request=None) -> bool:
    _token, code = issue_otp(user, OtpPurpose.CHANGE_PASSWORD)
    sent = deliver_otp(user, code, OtpPurpose.CHANGE_PASSWORD, request=request)
    log_event("change_password_otp_sent", target=user, request=request, email_sent=sent)
    return sent


def change_password(*, user, new_password, request=None) -> None:
    """Đặt mật khẩu mới (đã được form kiểm tra mật khẩu cũ/độ mạnh/OTP)."""
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    log_event("password_changed", actor=user, target=user, request=request)
