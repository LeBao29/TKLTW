from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import BaseModel
from apps.opportunities.models import OpportunityStatus


class AppendOnlyError(Exception):
    pass


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AppendOnlyError("AuditLog là append-only: không được cập nhật.")

    def delete(self):
        raise AppendOnlyError("AuditLog là append-only: không được xóa.")


class AuditLog(BaseModel):
    """Nhật ký thao tác nhạy cảm (ROADMAP 6.1). Append-only; không lưu mật khẩu/OTP/bí mật."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs"
    )
    action = models.CharField(max_length=60)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.BigIntegerField(null=True, blank=True)
    reason = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["target_type", "target_id", "created_at"], name="moderation_audit_target_idx"),
            models.Index(fields=["actor", "created_at"], name="moderation_audit_actor_idx"),
        ]

    def __str__(self):
        return f"{self.action} #{self.pk}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AppendOnlyError("AuditLog là append-only: không được sửa.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("AuditLog là append-only: không được xóa.")


class ReportStatus(models.TextChoices):
    OPEN = "OPEN", "Mới tiếp nhận"
    IN_REVIEW = "IN_REVIEW", "Đang xử lý"
    RESOLVED = "RESOLVED", "Đã xử lý"
    REJECTED = "REJECTED", "Không chấp nhận"


class Report(BaseModel):
    """Báo cáo vi phạm (MD077; xử lý ở MD086–087). ``title`` = lý do (loại vi phạm), ``reason`` = mô tả chi tiết."""

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reports_made")
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reports_received"
    )
    target_opportunity = models.ForeignKey(
        "opportunities.Opportunity", null=True, blank=True, on_delete=models.PROTECT, related_name="reports"
    )
    title = models.CharField(max_length=150)
    reason = models.TextField()
    evidence = models.FileField(upload_to="moderation/evidence/%Y/%m/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=ReportStatus.choices, default=ReportStatus.OPEN)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports_assigned"
    )
    resolution = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        permissions = [
            ("verify_certificate", "Xác minh bằng cấp, chứng chỉ"),
            ("verify_company", "Xác thực doanh nghiệp"),
            ("handle_report", "Xử lý báo cáo vi phạm"),
            ("monitor_opportunities", "Theo dõi trạng thái tin toàn hệ thống"),
            ("review_opportunity", "Duyệt/từ chối tin học việc"),
            ("moderate_content", "Kiểm duyệt nội dung và gỡ tin vi phạm"),
            ("lock_reported_account", "Khóa tài khoản theo báo cáo được phân công"),
        ]
        indexes = [
            models.Index(fields=["status", "created_at"], name="moderation_report_status_idx"),
            models.Index(fields=["reporter", "created_at"], name="moderation_report_reporter_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(Q(target_user__isnull=False, target_opportunity__isnull=True)
                           | Q(target_user__isnull=True, target_opportunity__isnull=False)),
                name="moderation_report_exactly_one_target",
            ),
            models.CheckConstraint(condition=Q(status__in=ReportStatus.values), name="moderation_report_status_valid"),
        ]

    @property
    def code(self) -> str:
        """Mã báo cáo hiển thị cho người gửi (MD077 Output)."""
        return f"RPT-{self.created_at:%Y}-{self.pk:06d}"

    def __str__(self):
        return self.code


class ModerationKind(models.TextChoices):
    REVIEW = "REVIEW", "Duyệt tin"  # MD083
    CONTENT_CHECK = "CONTENT_CHECK", "Kiểm duyệt nội dung"  # MD084
    REMOVAL = "REMOVAL", "Gỡ tin"  # MD085


class ModerationOutcome(models.TextChoices):
    APPROVED = "APPROVED", "Đã duyệt"
    REJECTED = "REJECTED", "Từ chối"
    CLEAR = "CLEAR", "Không vi phạm"
    WARNED = "WARNED", "Cảnh cáo"
    REMOVED = "REMOVED", "Đã gỡ"


class ModerationRecord(BaseModel):
    """Lịch sử kiểm duyệt tin (append-only): ai, khi nào, quyết định gì, vì sao. Doanh nghiệp đọc lý do từ đây."""

    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.PROTECT, related_name="moderation_records")
    kind = models.CharField(max_length=20, choices=ModerationKind.choices)
    outcome = models.CharField(max_length=20, choices=ModerationOutcome.choices)
    from_status = models.CharField(max_length=20)
    to_status = models.CharField(max_length=20)
    reason = models.TextField(blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="moderation_records")
    report = models.ForeignKey(Report, null=True, blank=True, on_delete=models.SET_NULL, related_name="moderation_records")
    flags = models.JSONField(default=list, blank=True)  # dấu hiệu quy tắc tại thời điểm kiểm duyệt

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["opportunity", "created_at"], name="moderation_record_opp_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=ModerationKind.values), name="moderation_record_kind_valid"),
            models.CheckConstraint(condition=Q(outcome__in=ModerationOutcome.values), name="moderation_record_outcome_valid"),
            models.CheckConstraint(condition=Q(from_status__in=OpportunityStatus.values), name="moderation_record_from_valid"),
            models.CheckConstraint(condition=Q(to_status__in=OpportunityStatus.values), name="moderation_record_to_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AppendOnlyError("ModerationRecord là append-only: không được sửa.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("ModerationRecord là append-only: không được xóa.")


class ReportReply(BaseModel):
    """Phản hồi kết quả xử lý gửi tới người báo cáo (MD087). Append-only."""

    report = models.ForeignKey(Report, on_delete=models.PROTECT, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="report_replies")
    body = models.TextField()

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["report", "created_at"], name="moderation_reply_report_idx")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AppendOnlyError("ReportReply là append-only: không được sửa.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("ReportReply là append-only: không được xóa.")
