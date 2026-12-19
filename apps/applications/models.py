from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from core.models import BaseModel

class ApplicationStatus(models.TextChoices):
    SUBMITTED = 'SUBMITTED', 'Submitted'
    REVIEWING = 'REVIEWING', 'Reviewing'
    INTERVIEW = 'INTERVIEW', 'Interview'
    OFFERED = 'OFFERED', 'Offered'
    REJECTED = 'REJECTED', 'Rejected'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    WITHDRAWN = 'WITHDRAWN', 'Withdrawn'
    IN_PROGRESS = 'IN_PROGRESS', 'In progress'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'

# Accepted, ongoing and completed placements consume recruitment capacity.
RESERVED_STATUSES = {ApplicationStatus.ACCEPTED, ApplicationStatus.IN_PROGRESS, ApplicationStatus.COMPLETED}

class Application(BaseModel):
    Status = ApplicationStatus
    student = models.ForeignKey('students.StudentProfile', on_delete=models.PROTECT)
    opportunity = models.ForeignKey('opportunities.Opportunity', on_delete=models.PROTECT)
    cv_file_snapshot = models.FileField(upload_to='applications/cv/', max_length=255, null=True, blank=True)
    recruiter = models.ForeignKey("companies.CompanyStaffGrant", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    mentor = models.ForeignKey("companies.CompanyStaffGrant", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    cover_note = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=ApplicationStatus.choices, default=ApplicationStatus.SUBMITTED)
    submitted_at = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['student','opportunity'], condition=~Q(status='WITHDRAWN'), name='application_student_opp_current_uq'), models.CheckConstraint(condition=Q(status__in=ApplicationStatus.values), name='application_status_valid')]
        indexes = [models.Index(fields=f, name=n) for f,n in [(['opportunity','status'],'app_opp_status_ix'),(['student','status'],'app_student_status_ix'),(['status','submitted_at'],'app_status_submitted_ix')]]

class HistoryQuerySet(models.QuerySet):
    def bulk_create(self, objs, *args, **kwargs):
        objs = list(objs)
        for obj in objs:
            obj._validate_status_change()
        return super().bulk_create(objs, *args, **kwargs)
    def update(self, **kwargs):
        raise ValidationError('Application history is append-only.')
    def delete(self):
        raise ValidationError('Application history is append-only.')
    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError('Application history is append-only.')

class ApplicationHistory(BaseModel):
    application = models.ForeignKey(Application, on_delete=models.PROTECT)
    from_status = models.CharField(max_length=20, choices=ApplicationStatus.choices, null=True, blank=True)
    to_status = models.CharField(max_length=20, choices=ApplicationStatus.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.TextField(blank=True)
    objects = HistoryQuerySet.as_manager()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(from_status__isnull=True)|Q(from_status__in=ApplicationStatus.values), name='app_history_from_valid'), models.CheckConstraint(condition=Q(to_status__in=ApplicationStatus.values), name='app_history_to_valid')]
        indexes = [models.Index(fields=['application','created_at'], name='app_history_created_ix')]
    def _validate_status_change(self):
        if self.from_status is not None and self.from_status == self.to_status:
            raise ValidationError({'to_status': 'History must record a status change.'})

    def clean(self):
        super().clean()
        self._validate_status_change()

    def save(self, *args, **kwargs):
        if not self._state.adding or (self.pk is not None and type(self).objects.filter(pk=self.pk).exists()):
            raise ValidationError('Application history is append-only.')
        self._validate_status_change()
        kwargs['force_insert'] = True
        return super().save(*args, **kwargs)
    def delete(self, *args, **kwargs):
        raise ValidationError('Application history is append-only.')
