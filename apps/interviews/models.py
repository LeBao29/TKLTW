from django.core.exceptions import ValidationError
from django.db import models

from core.models import BaseModel


class InterviewMode(models.TextChoices):
    ONLINE = "ONLINE", "Trực tuyến"
    OFFLINE = "OFFLINE", "Trực tiếp"


class InterviewStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ xác nhận"
    CONFIRMED = "CONFIRMED", "Đã xác nhận"
    DECLINED = "DECLINED", "Đã từ chối"
    CANCELLED = "CANCELLED", "Đã hủy"
    COMPLETED = "COMPLETED", "Đã hoàn thành"


class Interview(BaseModel):
    """Lịch phỏng vấn hoặc trao đổi học việc."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="interviews",
        verbose_name="Đơn ứng tuyển",
    )

    starts_at = models.DateTimeField(
        verbose_name="Thời gian bắt đầu",
    )

    ends_at = models.DateTimeField(
        verbose_name="Thời gian kết thúc",
    )

    mode = models.CharField(
        max_length=20,
        choices=InterviewMode.choices,
        verbose_name="Hình thức phỏng vấn",
    )

    location_or_link = models.CharField(
        max_length=500,
        verbose_name="Địa điểm hoặc đường dẫn",
    )

    status = models.CharField(
        max_length=20,
        choices=InterviewStatus.choices,
        default=InterviewStatus.PENDING,
        verbose_name="Trạng thái",
    )

    class Meta:
        verbose_name = "Lịch phỏng vấn"
        verbose_name_plural = "Lịch phỏng vấn"

        ordering = ["starts_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    ends_at__gt=models.F("starts_at")
                ),
                name="ck_interview_valid_time",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    mode__in=InterviewMode.values
                ),
                name="ck_interview_valid_mode",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=InterviewStatus.values
                ),
                name="ck_interview_valid_status",
            ),
        ]

        indexes = [
            models.Index(
                fields=["application", "status"],
                name="idx_interview_app_status",
            ),
            models.Index(
                fields=["starts_at", "status"],
                name="idx_interview_start_status",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if (
            self.starts_at
            and self.ends_at
            and self.ends_at <= self.starts_at
        ):
            errors["ends_at"] = (
                "Thời gian kết thúc phải sau "
                "thời gian bắt đầu."
            )

        if (
            not self.location_or_link
            or not self.location_or_link.strip()
        ):
            errors["location_or_link"] = (
                "Vui lòng nhập địa điểm "
                "hoặc đường dẫn phỏng vấn."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f"Lịch phỏng vấn #{self.pk} - "
            f"Đơn #{self.application_id} - "
            f"{self.get_status_display()}"
        )