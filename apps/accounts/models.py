from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from core.models import BaseModel

from .conf import OTP_ATTEMPTS_CAP
from .validators import normalize_email, normalize_phone


class UserRole(models.TextChoices):
    STUDENT = "STUDENT", "Sinh viên"
    EMPLOYER = "EMPLOYER", "Doanh nghiệp"
    ADMIN = "ADMIN", "Quản trị viên"


class UserStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ xác thực"
    ACTIVE = "ACTIVE", "Đang hoạt động"
    LOCKED = "LOCKED", "Bị khóa"


class OtpPurpose(models.TextChoices):
    REGISTER = "REGISTER", "Xác thực đăng ký"
    PASSWORD_RESET = "PASSWORD_RESET", "Khôi phục mật khẩu"
    LOGIN_2FA = "LOGIN_2FA", "Xác thực đăng nhập quản trị"
    CHANGE_PASSWORD = "CHANGE_PASSWORD", "Xác nhận đổi mật khẩu"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_identifier(self, identifier: str):
        """Tìm tài khoản theo email hoặc số điện thoại (MD003); trả None nếu không có/không hợp lệ."""
        identifier = (identifier or "").strip()
        if not identifier:
            return None
        if "@" in identifier:
            return self.filter(email=normalize_email(identifier)).first()
        try:
            phone = normalize_phone(identifier)
        except Exception:  # ValidationError: không phải số điện thoại hợp lệ
            return None
        return self.filter(phone=phone).first()

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email là bắt buộc.")
        extra.setdefault("role", UserRole.STUDENT)
        extra.setdefault("status", UserStatus.PENDING)
        user = self.model(email=email, **extra)
        user.set_password(password)  # băm bằng hasher của Django; password=None -> không dùng được
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        """Admin không tự đăng ký công khai: chỉ tạo bằng lệnh createsuperuser/seed."""
        extra.update(
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )
        extra.setdefault("verified_at", timezone.now())
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Tài khoản dùng chung cho Sinh viên, Doanh nghiệp, Admin (ROADMAP mục 6.1: accounts.User)."""

    Role = UserRole
    Status = UserStatus

    email = models.EmailField("Email", max_length=254, unique=True)
    phone = models.CharField("Số điện thoại", max_length=20, unique=True, null=True, blank=True)
    role = models.CharField("Vai trò", max_length=20, choices=UserRole.choices, default=UserRole.STUDENT)
    status = models.CharField("Trạng thái", max_length=20, choices=UserStatus.choices, default=UserStatus.PENDING)
    is_active = models.BooleanField("Được phép dùng Django auth", default=True)
    is_staff = models.BooleanField("Nhân sự quản trị", default=False)
    verified_at = models.DateTimeField("Thời điểm xác thực", null=True, blank=True)
    admin_removed_at = models.DateTimeField("Thời điểm xóa quản trị viên", null=True, blank=True, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list = []

    class Meta:
        verbose_name = "Người dùng"
        verbose_name_plural = "Người dùng"
        permissions = [
            ("manage_students", "Xem, khóa/mở khóa tài khoản sinh viên"),
            ("manage_companies", "Xem, khóa/mở khóa tài khoản doanh nghiệp"),
            ("create_admin_account", "Tạo tài khoản quản trị"),
            ("manage_permissions", "Phân quyền người dùng và nhóm quản trị"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(role__in=UserRole.values), name="accounts_user_role_valid"),
            models.CheckConstraint(condition=Q(status__in=UserStatus.values), name="accounts_user_status_valid"),
            models.CheckConstraint(condition=Q(email=Lower("email")), name="accounts_user_email_lowercase"),
            models.CheckConstraint(
                condition=Q(phone__isnull=True) | ~Q(phone=""), name="accounts_user_phone_not_empty"
            ),
        ]
        indexes = [models.Index(fields=["role", "status"], name="accounts_user_role_status_idx")]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.email = normalize_email(self.email)
        self.phone = normalize_phone(self.phone) if self.phone else None
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.email

    def get_short_name(self):
        return self.email

    @property
    def can_login(self) -> bool:
        return self.is_active and self.status == UserStatus.ACTIVE and self.admin_removed_at is None

    @property
    def is_student(self) -> bool:
        return self.role == UserRole.STUDENT

    @property
    def is_employer(self) -> bool:
        return self.role == UserRole.EMPLOYER

    @property
    def is_admin_role(self) -> bool:
        return self.role == UserRole.ADMIN


class VerificationToken(BaseModel):
    """OTP một lần: hết hạn sau 5 phút, tối đa 5 lần thử. Chỉ lưu hash, không lưu mã gốc."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verification_tokens")
    purpose = models.CharField(max_length=20, choices=OtpPurpose.choices)
    token_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Mã xác thực"
        verbose_name_plural = "Mã xác thực"
        indexes = [models.Index(fields=["user", "purpose", "created_at"], name="accounts_vtoken_lookup_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(purpose__in=OtpPurpose.values), name="accounts_vtoken_purpose_valid"),
            models.CheckConstraint(condition=Q(attempts__gte=0, attempts__lte=OTP_ATTEMPTS_CAP), name="accounts_vtoken_attempts_ck"),
        ]

    def __str__(self):
        return f"{self.purpose} #{self.pk} user={self.user_id}"
