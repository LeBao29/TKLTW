from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import BaseModel


class Message(BaseModel):
    """Tin nhắn trao đổi giữa sinh viên và doanh nghiệp."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="messages",
        verbose_name="Đơn ứng tuyển",
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
        verbose_name="Người gửi",
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="received_messages",
        verbose_name="Người nhận",
    )

    body = models.TextField(
        verbose_name="Nội dung tin nhắn",
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Thời điểm đã đọc",
    )

    class Meta:
        verbose_name = "Tin nhắn"
        verbose_name_plural = "Tin nhắn"

        ordering = ["created_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=~models.Q(
                    sender=models.F("recipient")
                ),
                name="ck_message_distinct_users",
            ),
        ]

        indexes = [
            models.Index(
                fields=["application", "created_at"],
                name="idx_message_app_created",
            ),
            models.Index(
                fields=["recipient", "read_at"],
                name="idx_message_rec_read",
            ),
        ]

    @property
    def is_read(self):
        return self.read_at is not None

    def clean(self):
        super().clean()

        errors = {}

        if not self.body or not self.body.strip():
            errors["body"] = (
                "Nội dung tin nhắn không được để trống."
            )

        if (
            self.sender_id
            and self.recipient_id
            and self.sender_id == self.recipient_id
        ):
            errors["recipient"] = (
                "Người gửi và người nhận phải khác nhau."
            )

        if self.application_id:
            student_user_id = (
                self.application.student.user_id
            )

            employer_user_id = (
                self.application.opportunity.company.user_id
            )

            participants = {
                student_user_id,
                employer_user_id,
            }

            if (
                self.sender_id
                and self.sender_id not in participants
            ):
                errors["sender"] = (
                    "Người gửi không thuộc đơn ứng tuyển này."
                )

            if (
                self.recipient_id
                and self.recipient_id not in participants
            ):
                errors["recipient"] = (
                    "Người nhận không thuộc đơn ứng tuyển này."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f"Tin nhắn #{self.pk} - "
            f"Đơn #{self.application_id}"
        )