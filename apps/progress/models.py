from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
from django.db import models
from django.utils import timezone

from core.models import BaseModel
from apps.applications.models import ApplicationStatus


class Progress(BaseModel):
    """Nhật ký và tiến độ học việc của sinh viên."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="progress_entries",
        verbose_name="Đơn ứng tuyển",
    )

    report_date = models.DateField(
        default=timezone.localdate,
        verbose_name="Ngày báo cáo",
    )

    content = models.TextField(
        verbose_name="Nội dung nhật ký",
    )

    progress_percent = models.PositiveSmallIntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Phần trăm tiến độ",
    )

    class Meta:
        verbose_name = "Nhật ký học việc"
        verbose_name_plural = "Nhật ký học việc"

        ordering = ["-report_date", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    progress_percent__gte=0,
                    progress_percent__lte=100,
                ),
                name="ck_progress_percent_range",
            ),
        ]

        indexes = [
            models.Index(
                fields=["application", "report_date"],
                name="idx_progress_app_date",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.content or not self.content.strip():
            errors["content"] = (
                "Nội dung nhật ký không được để trống."
            )

        if (
            self.application_id
            and self.application.status
            != ApplicationStatus.IN_PROGRESS
        ):
            errors["application"] = (
                "Chỉ được cập nhật nhật ký khi "
                "đang trong quá trình học việc."
            )

        if (
            self.report_date
            and self.report_date > timezone.localdate()
        ):
            errors["report_date"] = (
                "Ngày báo cáo không được nằm "
                "trong tương lai."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f"Đơn #{self.application_id} - "
            f"{self.report_date} - "
            f"{self.progress_percent}%"
        )


class Evaluation(BaseModel):
    """Nhận xét và đánh giá của doanh nghiệp."""

    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="evaluations",
        verbose_name="Đơn ứng tuyển",
    )

    progress = models.ForeignKey(
        Progress,
        on_delete=models.PROTECT,
        related_name="evaluations",
        null=True,
        blank=True,
        verbose_name="Nhật ký liên quan",
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="learning_evaluations",
        verbose_name="Người đánh giá",
    )

    comment = models.TextField(
        verbose_name="Nội dung nhận xét",
    )

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
        verbose_name="Điểm đánh giá",
    )

    is_final = models.BooleanField(
        default=False,
        verbose_name="Đánh giá cuối kỳ",
    )

    class Meta:
        verbose_name = "Đánh giá học việc"
        verbose_name_plural = "Đánh giá học việc"

        ordering = ["-created_at", "-pk"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(score__isnull=True)
                    | models.Q(
                        score__gte=0,
                        score__lte=100,
                    )
                ),
                name="ck_evaluation_score_range",
            ),
            models.UniqueConstraint(
                fields=["application"],
                condition=models.Q(is_final=True),
                name="uq_evaluation_final_per_app",
            ),
        ]

        indexes = [
            models.Index(
                fields=["application", "is_final"],
                name="idx_evaluation_app_final",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.comment or not self.comment.strip():
            errors["comment"] = (
                "Nội dung nhận xét không được để trống."
            )

        if self.application_id:

            employer_user_id = (
                self.application.opportunity.company.user_id
            )

            if (
                self.reviewer_id
                and self.reviewer_id != employer_user_id
            ):
                errors["reviewer"] = (
                    "Chỉ doanh nghiệp sở hữu tin học việc "
                    "mới được đánh giá sinh viên."
                )

            if (
                self.progress_id
                and self.progress.application_id
                != self.application_id
            ):
                errors["progress"] = (
                    "Nhật ký không thuộc đơn ứng tuyển này."
                )

        if self.is_final and self.progress_id:
            errors["progress"] = (
                "Đánh giá cuối kỳ phải áp dụng cho "
                "toàn bộ quá trình học việc."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        evaluation_type = (
            "Đánh giá cuối kỳ"
            if self.is_final
            else "Nhận xét tiến độ"
        )

        return (
            f"{evaluation_type} - "
            f"Đơn #{self.application_id}"
        )