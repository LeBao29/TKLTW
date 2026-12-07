from django.db import models
from django.db.models import Q, F
from django.core.validators import MinValueValidator, MaxValueValidator
from core.models import BaseModel

class WeeklyInterval(BaseModel):
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)])
    start_time = models.PositiveSmallIntegerField(validators=[MaxValueValidator(1439)])
    end_time = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(1440)])
    valid_from = models.DateField()
    valid_to = models.DateField()

    class Meta:
        abstract = True


def interval_constraints(prefix, fields):
    return [
        models.CheckConstraint(condition=Q(weekday__range=(0, 6)), name=f'{prefix}_weekday_ck'),
        models.CheckConstraint(condition=Q(start_time__gte=0, end_time__lte=1440, start_time__lt=F('end_time')), name=f'{prefix}_minutes_ck'),
        models.CheckConstraint(condition=Q(valid_from__lte=F('valid_to')), name=f'{prefix}_dates_ck'),
        models.UniqueConstraint(fields=[*fields, 'weekday', 'start_time', 'end_time', 'valid_from', 'valid_to'], name=f'{prefix}_interval_uq'),
    ]


class AvailabilityKind(models.TextChoices):
    BUSY = 'BUSY', 'Bận'
    FREE = 'FREE', 'Rảnh'


class StudentSchedule(WeeklyInterval):
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE)
    subject = models.CharField(max_length=150, blank=True)

    class Meta:
        constraints = interval_constraints('study', ['student'])
        indexes = [models.Index(fields=['student', 'weekday'], name='study_student_weekday_ix')]


class Availability(WeeklyInterval):
    Kind = AvailabilityKind
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=AvailabilityKind.choices)

    class Meta:
        constraints = interval_constraints('avail', ['student', 'kind']) + [
            models.CheckConstraint(condition=Q(kind__in=AvailabilityKind.values), name='avail_kind_ck'),
        ]
        indexes = [models.Index(fields=['student', 'weekday'], name='avail_student_weekday_ix')]


class StudentWorkPreference(BaseModel):
    student = models.OneToOneField('students.StudentProfile', on_delete=models.CASCADE)
    max_hours_per_week = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(168)])
    available_from = models.DateField()
    available_to = models.DateField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(max_hours_per_week__range=(1, 168)), name='workpref_hours_ck'),
            models.CheckConstraint(condition=Q(available_from__lte=F('available_to')), name='workpref_dates_ck'),
        ]


class WorkSchedule(WeeklyInterval):
    opportunity = models.ForeignKey('opportunities.Opportunity', on_delete=models.CASCADE)
    mandatory = models.BooleanField(default=True)

    class Meta:
        constraints = interval_constraints('shift', ['opportunity'])
        indexes = [models.Index(fields=['opportunity', 'weekday'], name='shift_opp_weekday_ix')]
