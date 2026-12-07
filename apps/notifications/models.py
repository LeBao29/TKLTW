from django.conf import settings
from django.db import models

from core.models import BaseModel


class NotificationType(models.TextChoices):
    APPLICATION = "APPLICATION", "Ứng tuyển"
    MESSAGE = "MESSAGE", "Tin nhắn"
    INTERVIEW = "INTERVIEW", "Phỏng vấn"
    PROGRESS = "PROGRESS", "Tiến độ học việc"
    EVALUATION = "EVALUATION", "Đánh giá"
    SYSTEM = "SYSTEM", "Hệ thống"


class Notification(BaseModel):
    """Thông báo dành cho người dùng."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Người nhận",
    )

    type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
        verbose_name="Loại thông báo",
    )

    title = models.CharField(
        max_length=255,
        verbose_name="Tiêu đề",
    )

    body = models.TextField(
        verbose_name="Nội dung",
    )

    target_url = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="Đường dẫn liên quan",
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Thời điểm đã đọc",
    )

    class Meta:
        verbose_name = "Thông báo"
        verbose_name_plural = "Thông báo"

        ordering = ["-created_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    type__in=NotificationType.values
                ),
                name="ck_notification_valid_type",
            ),
        ]

        indexes = [
            models.Index(
                fields=["recipient", "read_at"],
                name="idx_notification_rec_read",
            ),
        ]

    @property
    def is_read(self):
        return self.read_at is not None

    def __str__(self):
        return self.title