
from django.db import models
from django.db.models import Q

from core.models import BaseModel


class OpportunityStatus(models.TextChoices):
    DRAFT = "DRAFT", "Bản nháp"
    PENDING = "PENDING", "Chờ duyệt"
    PUBLISHED = "PUBLISHED", "Đang đăng"
    REJECTED = "REJECTED", "Bị từ chối"
    PAUSED = "PAUSED", "Tạm dừng"
    CLOSED = "CLOSED", "Đã đóng"
    EXPIRED = "EXPIRED", "Hết hạn"
    REMOVED = "REMOVED", "Đã gỡ"


class WorkMode(models.TextChoices):
    ONSITE = "ONSITE", "Tại văn phòng"
    HYBRID = "HYBRID", "Kết hợp"
    REMOTE = "REMOTE", "Từ xa"


class Opportunity(BaseModel):
    Status = OpportunityStatus
    Mode = WorkMode

    company = models.ForeignKey(
        "companies.CompanyProfile",
        on_delete=models.PROTECT,
        related_name="opportunities",
    )
    position = models.ForeignKey(
        "catalogs.Position",
        on_delete=models.PROTECT,
        related_name="opportunities",
        null=True,
        blank=True,
    )

    title = models.CharField(max_length=200, blank=True, default="")
    description = models.TextField(blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    mode = models.CharField(
        max_length=20,
        choices=WorkMode.choices,
        blank=True,
        default="",
    )

    slots = models.PositiveSmallIntegerField(default=1)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    hours_per_week = models.PositiveSmallIntegerField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)

    benefits = models.TextField(blank=True, default="")
    conditions = models.TextField(blank=True, default="")
    allowance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=OpportunityStatus.choices,
        default=OpportunityStatus.DRAFT,
        db_index=True,
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["status", "deadline"],
                name="opp_status_deadline_idx",
            ),
            models.Index(
                fields=["company", "status"],
                name="opp_company_status_idx",
            ),
        ]

    def __str__(self):
        return self.title or f"Opportunity #{self.pk}"


class OpportunityRequirement(BaseModel):
    opportunity = models.ForeignKey(
        Opportunity,
        on_delete=models.CASCADE,
        related_name="requirements",
    )
    skill = models.ForeignKey(
        "catalogs.Skill",
        on_delete=models.PROTECT,
        related_name="opportunity_requirements",
        null=True,
        blank=True,
    )
    min_level = models.PositiveSmallIntegerField(default=1)
    required = models.BooleanField(default=True)

    class Meta:
        ordering = ["opportunity_id", "skill__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["opportunity", "skill"],
                name="uq_oppreq_opp_skill",
            ),
            models.CheckConstraint(
                condition=Q(min_level__gte=1, min_level__lte=5),
                name="opp_req_level_range_chk",
            ),
        ]

    def __str__(self):
        skill_name = self.skill.name if self.skill_id else "Yêu cầu kỹ năng"
        return f"{self.opportunity.title}: {skill_name}"


class Favorite(BaseModel):
    student = models.ForeignKey(
        "students.StudentProfile",
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    opportunity = models.ForeignKey(
        Opportunity,
        on_delete=models.CASCADE,
        related_name="favorites",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "opportunity"],
                name="uq_fav_student_opp",
            ),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student} — {self.opportunity}"
