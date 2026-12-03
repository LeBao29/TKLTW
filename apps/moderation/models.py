from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import BaseModel


class ReportStatus(models.TextChoices):
    OPEN = "OPEN", "Mới tiếp nhận"
    IN_REVIEW = "IN_REVIEW", "Đang xem xét"
    RESOLVED = "RESOLVED", "Đã xử lý"
    REJECTED = "REJECTED", "Từ chối"


class Report(BaseModel):
    """Báo cáo vi phạm từ Sinh viên hoặc Doanh nghiệp (MD077, MD080, MD086, MD087)."""

    Status = ReportStatus

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_reports",
        verbose_name="Người báo cáo",
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_reports",
        verbose_name="Tài khoản bị báo cáo",
    )
    target_opportunity = models.ForeignKey(
        "opportunities.Opportunity",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reports",
        verbose_name="Tin học việc bị báo cáo",
    )
    title = models.CharField("Tiêu đề vi phạm", max_length=150)
    reason = models.TextField("Lý do / Mô tả chi tiết")
    evidence = models.FileField(
        "Tệp minh chứng",
        upload_to="moderation/reports/%Y/%m/",
        null=True,
        blank=True,
    )
    status = models.CharField(
        "Trạng thái xử lý",
        max_length=20,
        choices=ReportStatus.choices,
        default=ReportStatus.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_reports",
        verbose_name="Quản trị viên phụ trách",
    )
    resolution = models.TextField("Kết quả xử lý / Phản hồi", blank=True, default="")
    resolved_at = models.DateTimeField("Thời điểm xử lý xong", null=True, blank=True)

    class Meta:
        verbose_name = "Báo cáo vi phạm"
        verbose_name_plural = "Báo cáo vi phạm"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="mod_report_status_idx"),
            models.Index(fields=["reporter", "created_at"], name="mod_report_reporter_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=ReportStatus.values),
                name="mod_report_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(target_user__isnull=False) & Q(target_opportunity__isnull=True))
                    | (Q(target_user__isnull=True) & Q(target_opportunity__isnull=False))
                ),
                name="mod_report_exactly_one_target",
            ),
        ]

    def __str__(self):
        return f"#{self.pk} - {self.title} ({self.get_status_display()})"

    @property
    def target_label(self) -> str:
        if self.target_user_id:
            return f"Tài khoản: {self.target_user}"
        if self.target_opportunity_id:
            return f"Tin học việc: {self.target_opportunity}"
        return "Không xác định"


class AuditLog(BaseModel):
    """Nhật ký kiểm duyệt và hành động nhạy cảm (append-only, MD075-MD087)."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="Người thực hiện",
    )
    action = models.CharField("Hành động", max_length=100)
    target_type = models.CharField("Loại đối tượng", max_length=100, blank=True, default="")
    target_id = models.BigIntegerField("ID đối tượng", null=True, blank=True)
    reason = models.TextField("Lý do / Ghi chú", blank=True, default="")
    metadata = models.JSONField("Dữ liệu bổ sung", default=dict, blank=True)

    class Meta:
        verbose_name = "Nhật ký kiểm duyệt"
        verbose_name_plural = "Nhật ký kiểm duyệt"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["target_type", "target_id"], name="mod_audit_target_idx"),
            models.Index(fields=["action", "created_at"], name="mod_audit_action_idx"),
        ]

    def __str__(self):
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.action} ({self.target_type}:{self.target_id})"
