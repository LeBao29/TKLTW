"""Models hồ sơ sinh viên (MD004-005, MD007-014 + StudentCV) chuẩn Data Dictionary 6.1."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from core.models import BaseModel

from .validators import validate_evidence_file, validate_image_file, validate_pdf_file


class StudentProfile(BaseModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
        verbose_name="Tài khoản",
    )
    full_name = models.CharField("Họ và tên", max_length=150)
    major = models.ForeignKey(
        "catalogs.Major",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="students",
        verbose_name="Ngành học",
    )
    year = models.PositiveSmallIntegerField("Năm học", null=True, blank=True)
    avatar = models.FileField(
        "Ảnh đại diện",
        upload_to="students/avatars/",
        blank=True,
        default="",
        validators=[validate_image_file],
    )
    bio = models.TextField("Giới thiệu bản thân", blank=True, default="")

    class Meta:
        verbose_name = "Hồ sơ sinh viên"
        verbose_name_plural = "Hồ sơ sinh viên"
        constraints = [
            models.CheckConstraint(
                condition=Q(year__isnull=True) | Q(year__gt=0),
                name="ck_students_profile_year_positive",
            )
        ]

    def __str__(self) -> str:
        return self.full_name or str(self.user)


class StudentCV(BaseModel):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="cvs",
        verbose_name="Sinh viên",
    )
    title = models.CharField("Tên bản CV", max_length=150)
    file = models.FileField(
        "Tệp CV (PDF)",
        upload_to="private/students/cvs/",
        validators=[validate_pdf_file],
    )
    is_current = models.BooleanField("Đang là CV hiện hành", default=True)

    class Meta:
        ordering = ["-is_current", "-created_at"]
        verbose_name = "CV sinh viên"
        verbose_name_plural = "Danh sách CV sinh viên"
        constraints = [
            models.UniqueConstraint(
                fields=["student"],
                condition=Q(is_current=True),
                name="uq_students_single_current_cv",
            )
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.student.full_name})"


class CertificateStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ xác minh"
    VERIFIED = "VERIFIED", "Đã xác minh"
    REJECTED = "REJECTED", "Bị từ chối"


class Certificate(BaseModel):
    Status = CertificateStatus

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="certificates",
        verbose_name="Sinh viên",
    )
    name = models.CharField("Tên bằng cấp / chứng chỉ", max_length=150)
    issuer = models.CharField("Đơn vị cấp", max_length=150)
    issue_date = models.DateField("Ngày cấp", null=True, blank=True)
    serial = models.CharField("Mã chứng chỉ / số hiệu", max_length=100, blank=True, default="")
    evidence = models.FileField(
        "Tệp minh chứng (PDF/JPG/PNG)",
        upload_to="private/students/certificates/",
        blank=True,
        default="",
        validators=[validate_evidence_file],
    )
    status = models.CharField(
        "Trạng thái xác minh",
        max_length=20,
        choices=CertificateStatus.choices,
        default=CertificateStatus.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_certificates",
        verbose_name="Người duyệt",
    )
    reviewed_at = models.DateTimeField("Thời điểm duyệt", null=True, blank=True)
    review_note = models.TextField("Ghi chú xác minh", blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Bằng cấp / Chứng chỉ"
        verbose_name_plural = "Bằng cấp và chứng chỉ"

    def __str__(self) -> str:
        return f"{self.name} — {self.issuer}"


class StudentSkill(BaseModel):
    LEVEL_CHOICES = [
        (1, "1 - Cơ bản"),
        (2, "2 - Hiểu biết"),
        (3, "3 - Thực hành tốt"),
        (4, "4 - Thành thạo"),
        (5, "5 - Chuyên sâu"),
    ]

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="skills",
        verbose_name="Sinh viên",
    )
    skill = models.ForeignKey(
        "catalogs.Skill",
        on_delete=models.PROTECT,
        related_name="student_skills",
        verbose_name="Kỹ năng",
    )
    level = models.PositiveSmallIntegerField("Mức độ thành thạo", choices=LEVEL_CHOICES)
    evidence = models.CharField(
        "Minh chứng (link dự án / mô tả ngắn)",
        max_length=255,
        blank=True,
        default="",
    )

    class Meta:
        ordering = ["-level", "skill__name"]
        verbose_name = "Kỹ năng sinh viên"
        verbose_name_plural = "Kỹ năng sinh viên"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "skill"],
                name="uq_students_student_skill",
            ),
            models.CheckConstraint(
                condition=Q(level__gte=1, level__lte=5),
                name="ck_students_skill_level_range",
            ),
        ]

    @property
    def percent(self) -> int:
        return self.level * 20

    def __str__(self) -> str:
        return f"{self.skill.name} (Mức {self.level}/5)"


class WorkMode(models.TextChoices):
    ONSITE = "ONSITE", "Tại văn phòng (Onsite)"
    HYBRID = "HYBRID", "Kết hợp (Hybrid)"
    REMOTE = "REMOTE", "Từ xa (Remote)"


class Preference(BaseModel):
    Mode = WorkMode

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="preferences",
        verbose_name="Sinh viên",
    )
    position = models.ForeignKey(
        "catalogs.Position",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="student_preferences",
        verbose_name="Vị trí mong muốn",
    )
    mode = models.CharField(
        "Hình thức học việc",
        max_length=20,
        choices=WorkMode.choices,
        blank=True,
        default="",
    )
    location = models.CharField("Địa điểm mong muốn", max_length=150, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Nguyện vọng học việc"
        verbose_name_plural = "Nguyện vọng học việc"

    def clean(self):
        if not self.position_id and not (self.mode or "").strip() and not (self.location or "").strip():
            raise ValidationError("Vui lòng chọn ít nhất một tiêu chí (vị trí, hình thức hoặc địa điểm).")

    def __str__(self) -> str:
        parts = []
        if self.position_id:
            parts.append(self.position.name)
        if self.mode:
            parts.append(self.get_mode_display())
        if self.location:
            parts.append(self.location)
        return " · ".join(parts) or "Nguyện vọng học việc"
