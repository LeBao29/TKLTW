from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from core.models import BaseModel


class OpportunityStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Nháp'
    PENDING = 'PENDING', 'Chờ đăng (tin cũ)'
    PUBLISHED = 'PUBLISHED', 'Đã đăng'
    REJECTED = 'REJECTED', 'Từ chối'
    PAUSED = 'PAUSED', 'Tạm dừng'
    CLOSED = 'CLOSED', 'Đã đóng'
    EXPIRED = 'EXPIRED', 'Hết hạn'
    REMOVED = 'REMOVED', 'Đã gỡ'


class OpportunityMode(models.TextChoices):
    ONSITE = 'ONSITE', 'Trực tiếp'
    REMOTE = 'REMOTE', 'Từ xa'
    HYBRID = 'HYBRID', 'Kết hợp'


class Opportunity(BaseModel):
    Status = OpportunityStatus
    Mode = OpportunityMode
    company = models.ForeignKey('companies.CompanyProfile', on_delete=models.PROTECT)
    position = models.ForeignKey('catalogs.Position', on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    location = models.TextField(blank=True)
    mode = models.CharField(max_length=20, choices=OpportunityMode.choices, null=True, blank=True)
    slots = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    hours_per_week = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(168)])
    deadline = models.DateField(null=True, blank=True)
    benefits = models.TextField(blank=True)
    conditions = models.TextField(blank=True)
    allowance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    status = models.CharField(max_length=20, choices=OpportunityStatus.choices, default=OpportunityStatus.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(status__in=OpportunityStatus.values), name='opp_status_valid'),
            models.CheckConstraint(condition=Q(mode__isnull=True)|Q(mode__in=OpportunityMode.values), name='opp_mode_valid'),
            models.CheckConstraint(condition=Q(slots__isnull=True)|Q(slots__gt=0), name='opp_slots_positive'),
            models.CheckConstraint(condition=Q(hours_per_week__isnull=True)|Q(hours_per_week__range=(Decimal("0.01"),168)), name='opp_hours_valid'),
            models.CheckConstraint(condition=Q(allowance__isnull=True)|Q(allowance__gte=0), name='opp_allowance_valid'),
            models.CheckConstraint(condition=Q(start_date__isnull=True)|Q(end_date__isnull=True)|Q(end_date__gte=F('start_date')), name='opp_dates_valid'),
            models.CheckConstraint(condition=Q(status='DRAFT')|(~Q(description='') & ~Q(location='') & Q(mode__isnull=False, slots__isnull=False, hours_per_week__isnull=False, deadline__isnull=False)), name='opp_nondraft_complete'),
        ]
        indexes = [models.Index(fields=fields, name=name) for fields,name in [(['status','deadline'],'opp_status_deadline_ix'),(['company','status'],'opp_company_status_ix'),(['status','published_at'],'opp_status_published_ix'),(['position','status'],'opp_position_status_ix')]]

    def clean(self):
        super().clean()
        errors = {}
        if not self.title.strip():
            errors['title'] = 'Không được để trống.'
        if self.status != OpportunityStatus.DRAFT:
            for field in ('description','location'):
                if not getattr(self, field).strip():
                    errors[field] = 'Bắt buộc ngoài trạng thái nháp.'
            for field in ('mode','slots','hours_per_week','deadline'):
                if getattr(self, field) is None:
                    errors[field] = 'Bắt buộc ngoài trạng thái nháp.'
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class OpportunityRequirement(BaseModel):
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE)
    skill = models.ForeignKey('catalogs.Skill', on_delete=models.PROTECT)
    min_level = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    required = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['opportunity','skill'], name='opp_requirement_skill_uq'), models.CheckConstraint(condition=Q(min_level__range=(1,5)), name='opp_requirement_level_ck')]

# Compatibility alias for application workflow tests.
WorkMode = OpportunityMode
