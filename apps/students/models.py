from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from core.models import BaseModel

class ReviewStatus(models.TextChoices):
    PENDING = 'PENDING', 'Chờ duyệt'
    VERIFIED = 'VERIFIED', 'Đã xác minh'
    REJECTED = 'REJECTED', 'Từ chối'

class StudentProfile(BaseModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    full_name = models.CharField(max_length=150)
    major = models.ForeignKey('catalogs.Major', on_delete=models.PROTECT, null=True, blank=True)
    year = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    avatar = models.ImageField(upload_to='students/avatars/', max_length=255, null=True, blank=True)
    bio = models.TextField(blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(year__isnull=True)|Q(year__gt=0), name='student_year_positive')]
    def clean(self):
        super().clean()
        if self.user_id and self.user.role != 'STUDENT':
            raise ValidationError({'user': 'Yêu cầu tài khoản sinh viên.'})
        if not self.full_name.strip():
            raise ValidationError({'full_name': 'Không được để trống.'})

class StudentCV(BaseModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to='private/cv/', max_length=255, validators=[FileExtensionValidator(['pdf'])])
    is_current = models.BooleanField(default=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['student'], condition=Q(is_current=True), name='student_one_current_cv')]

class Certificate(BaseModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    issuer = models.CharField(max_length=200)
    issue_date = models.DateField(null=True, blank=True)
    serial = models.CharField(max_length=100, blank=True)
    evidence = models.FileField(upload_to='private/certificates/', max_length=255, null=True, blank=True)
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(status__in=ReviewStatus.values), name='certificate_status_valid')]
        indexes = [models.Index(fields=['status','created_at'], name='cert_status_created_ix'), models.Index(fields=['student','status'], name='cert_student_status_ix')]

class StudentSkill(BaseModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    skill = models.ForeignKey('catalogs.Skill', on_delete=models.PROTECT)
    level = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    evidence = models.FileField(upload_to='private/skills/', max_length=255, null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['student','skill'], name='student_skill_unique'), models.CheckConstraint(condition=Q(level__range=(1,5)), name='student_skill_level_valid')]

class Preference(BaseModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    position = models.ForeignKey('catalogs.Position', on_delete=models.PROTECT, null=True, blank=True)
    mode = models.CharField(max_length=20, choices=[(x,x) for x in ('ONSITE','REMOTE','HYBRID')], null=True, blank=True)
    location = models.TextField(blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(mode__isnull=True)|Q(mode__in=['ONSITE','REMOTE','HYBRID']), name='preference_mode_valid'), models.CheckConstraint(condition=Q(position__isnull=False)|Q(mode__isnull=False)|~Q(location=''), name='preference_has_criterion')]
    def clean(self):
        super().clean()
        self.location = self.location.strip()
        self.mode = self.mode or None
        if not (self.position_id or self.mode or self.location):
            raise ValidationError('Cần ít nhất một nguyện vọng.')
