"""Models hồ sơ doanh nghiệp (MD016-018, MD059, phối hợp MD078) chuẩn Data Dictionary 6.1."""
from django.conf import settings
from django.db import models

from apps.students.validators import validate_evidence_file, validate_image_file
from core.models import BaseModel


class CompanyStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ xác minh"
    VERIFIED = "VERIFIED", "Đã xác minh"
    REJECTED = "REJECTED", "Bị từ chối"


class CompanyProfile(BaseModel):
    Status = CompanyStatus

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_profile",
        verbose_name="Tài khoản",
    )
    name = models.CharField("Tên doanh nghiệp", max_length=150)
    tax_code = models.CharField("Mã số thuế", max_length=20, unique=True)
    description = models.TextField("Mô tả doanh nghiệp", blank=True, default="")
    field = models.CharField("Lĩnh vực hoạt động", max_length=150)
    address = models.CharField("Địa chỉ trụ sở", max_length=255)
    logo = models.FileField(
        "Logo doanh nghiệp",
        upload_to="companies/logos/",
        blank=True,
        default="",
        validators=[validate_image_file],
    )
    contact_name = models.CharField("Tên người liên hệ", max_length=150)
    contact_title = models.CharField("Chức vụ người liên hệ", max_length=150, blank=True, default="")
    contact_email = models.EmailField("Email liên hệ", max_length=254)
    contact_phone = models.CharField("Số điện thoại liên hệ", max_length=20, blank=True, default="")
    status = models.CharField(
        "Trạng thái xác minh",
        max_length=20,
        choices=CompanyStatus.choices,
        default=CompanyStatus.PENDING,
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Hồ sơ doanh nghiệp"
        verbose_name_plural = "Hồ sơ doanh nghiệp"

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.tax_code = self.tax_code.strip()
        self.field = self.field.strip()
        self.address = self.address.strip()
        self.contact_name = self.contact_name.strip()
        self.contact_title = (self.contact_title or "").strip()
        self.contact_email = self.contact_email.strip().lower()
        self.contact_phone = (self.contact_phone or "").strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class LegalDocument(BaseModel):
    Status = CompanyStatus

    company = models.ForeignKey(
        CompanyProfile,
        on_delete=models.CASCADE,
        related_name="legal_documents",
        verbose_name="Doanh nghiệp",
    )
    license_no = models.CharField("Số giấy phép kinh doanh", max_length=100)
    issue_date = models.DateField("Ngày cấp", null=True, blank=True)
    file = models.FileField(
        "Tệp giấy phép (PDF/JPG/PNG)",
        upload_to="private/companies/legal/",
        validators=[validate_evidence_file],
    )
    status = models.CharField(
        "Trạng thái duyệt",
        max_length=20,
        choices=CompanyStatus.choices,
        default=CompanyStatus.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_legal_documents",
        verbose_name="Người duyệt",
    )
    reviewed_at = models.DateTimeField("Thời điểm duyệt", null=True, blank=True)
    review_note = models.TextField("Ghi chú xác minh", blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Hồ sơ pháp lý"
        verbose_name_plural = "Hồ sơ pháp lý doanh nghiệp"

    def __str__(self) -> str:
        return f"{self.license_no} ({self.company.name})"
