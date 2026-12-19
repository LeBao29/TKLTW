from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, F
from core.models import BaseModel

class InterviewMode(models.TextChoices):
    ONLINE = 'ONLINE', 'Online'
    OFFLINE = 'OFFLINE', 'Offline'

class InterviewStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    DECLINED = 'DECLINED', 'Declined'
    CANCELLED = 'CANCELLED', 'Cancelled'
    COMPLETED = 'COMPLETED', 'Completed'

class Interview(BaseModel):
    Mode = InterviewMode
    Status = InterviewStatus
    application = models.ForeignKey('applications.Application', on_delete=models.PROTECT)
    interviewer = models.ForeignKey("companies.CompanyStaffGrant", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    starts_at = models.DateTimeField()
    # Legacy planned end time; new interviews only require an appointment time.
    ends_at = models.DateTimeField(null=True, blank=True)
    mode = models.CharField(max_length=20, choices=InterviewMode.choices)
    location_or_link = models.TextField()
    status = models.CharField(max_length=20, choices=InterviewStatus.choices, default=InterviewStatus.PENDING)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(starts_at__lt=F('ends_at')), name='interview_time_valid'), models.CheckConstraint(condition=Q(mode__in=InterviewMode.values), name='interview_mode_valid'), models.CheckConstraint(condition=Q(status__in=InterviewStatus.values), name='interview_status_valid')]
        indexes = [models.Index(fields=['application','starts_at'], name='interview_app_start_ix'), models.Index(fields=['status','starts_at'], name='interview_status_start_ix')]
    def clean(self):
        super().clean()
        if not self.location_or_link.strip():
            raise ValidationError({'location_or_link':'Location or link is required.'})
