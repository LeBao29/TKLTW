from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel


class ApplicationStatus(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Đã gửi đơn"
    REVIEWING = "REVIEWING", "Đang xem xét"
    INTERVIEW = "INTERVIEW", "Đang phỏng vấn"
    OFFERED = "OFFERED", "Đã gửi đề nghị"
    ACCEPTED = "ACCEPTED", "Đã chấp nhận"
    IN_PROGRESS = "IN_PROGRESS", "Đang học việc"
    COMPLETED = "COMPLETED", "Hoàn thành"
    REJECTED = "REJECTED", "Bị từ chối"
    WITHDRAWN = "WITHDRAWN", "Đã rút đơn"
    CANCELLED = "CANCELLED", "Đã hủy học việc"


class Application(BaseModel):
    """Đơn ứng tuyển học việc của sinh viên."""

    student = models.ForeignKey(
        "students.StudentProfile",
        on_delete=models.PROTECT,
        related_name="applications",
        verbose_name="Sinh viên",
    )

    opportunity = models.ForeignKey(
        "opportunities.Opportunity",
        on_delete=models.PROTECT,
        related_name="applications",
        verbose_name="Tin học việc",
    )

    cv_file_snapshot = models.FileField(
        upload_to="private/applications/cvs/%Y/%m/",
        max_length=255,
        blank=True,
        verbose_name="CV tại thời điểm ứng tuyển",
    )

    cover_note = models.TextField(
        blank=True,
        verbose_name="Thư giới thiệu",
    )

    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        verbose_name="Trạng thái",
    )

    submitted_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        verbose_name="Thời gian gửi đơn",
    )

    class Meta:
        verbose_name = "Đơn ứng tuyển"
        verbose_name_plural = "Đơn ứng tuyển"

        ordering = ["-submitted_at", "-pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["student", "opportunity"],
                name="uq_application_student_opportunity",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=ApplicationStatus.values
                ),
                name="ck_application_valid_status",
            ),
        ]

        indexes = [
            models.Index(
                fields=["opportunity", "status"],
                name="idx_app_opportunity_status",
            ),
        ]

    def __str__(self):
        return (
            f"{self.student} - "
            f"{self.opportunity} - "
            f"{self.get_status_display()}"
        )


class ApplicationHistory(BaseModel):
    """Lịch sử thay đổi trạng thái đơn ứng tuyển."""

    application = models.ForeignKey(
        Application,
        on_delete=models.PROTECT,
        related_name="histories",
        verbose_name="Đơn ứng tuyển",
    )

    from_status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        blank=True,
        null=True,
        verbose_name="Trạng thái trước",
    )

    to_status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        verbose_name="Trạng thái sau",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="application_status_changes",
        verbose_name="Người thực hiện",
    )

    reason = models.TextField(
        blank=True,
        verbose_name="Lý do thay đổi",
    )

    class Meta:
        verbose_name = "Lịch sử ứng tuyển"
        verbose_name_plural = "Lịch sử ứng tuyển"

        ordering = ["created_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(from_status__isnull=True)
                    | models.Q(
                        from_status__in=ApplicationStatus.values
                    )
                ),
                name="ck_apphistory_from_status",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    to_status__in=ApplicationStatus.values
                ),
                name="ck_apphistory_to_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(from_status__isnull=True)
                    | ~models.Q(
                        from_status=models.F("to_status")
                    )
                ),
                name="ck_apphistory_status_changed",
            ),
        ]

    def __str__(self):
        return (
            f"Đơn #{self.application_id}: "
            f"{self.from_status or 'INITIAL'} "
            f"-> {self.to_status}"
        )