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

class CompanyProfile(BaseModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    tax_code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    field = models.CharField(max_length=120)
    address = models.TextField()
    logo = models.ImageField(upload_to='companies/logos/', max_length=255, null=True, blank=True)
    contact_name = models.CharField(max_length=150)
    contact_title = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(max_length=254)
    contact_phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(status__in=ReviewStatus.values), name='company_status_valid')]
        indexes = [models.Index(fields=['status','created_at'], name='company_status_created_ix')]
    def clean(self):
        super().clean()
        if self.user_id and self.user.role != 'EMPLOYER':
            raise ValidationError({'user': 'Yêu cầu tài khoản doanh nghiệp.'})
        for field in ('name','tax_code','field','address','contact_name'):
            value = getattr(self, field).strip()
            if not value:
                raise ValidationError({field: 'Không được để trống.'})
            setattr(self, field, value)

class LegalDocument(BaseModel):
    company = models.ForeignKey(CompanyProfile, on_delete=models.PROTECT)
    license_no = models.CharField(max_length=100)
    issue_date = models.DateField(null=True, blank=True)
    file = models.FileField(upload_to='private/legal/', max_length=255, validators=[FileExtensionValidator(['pdf','jpg','jpeg','png'])])
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(status__in=ReviewStatus.values), name='legal_status_valid')]
        indexes = [models.Index(fields=['company','created_at'], name='legal_company_created_ix'), models.Index(fields=['status','created_at'], name='legal_status_created_ix')]

# Compatibility alias for application workflows; no schema change.
CompanyStatus = ReviewStatus
