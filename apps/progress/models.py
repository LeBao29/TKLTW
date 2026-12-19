from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from core.models import BaseModel


class Progress(BaseModel):
    application = models.ForeignKey('applications.Application', on_delete=models.PROTECT)
    report_date = models.DateField()
    content = models.TextField()
    progress_percent = models.PositiveSmallIntegerField(validators=[MaxValueValidator(100)])

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(progress_percent__range=(0, 100)), name='progress_percent_valid')]
        indexes = [models.Index(fields=['application', 'report_date'], name='progress_app_date_ix')]

    def clean(self):
        super().clean()
        errors = {}
        if not self.content.strip():
            errors['content'] = 'Không được để trống.'
        if self.report_date and self.report_date > timezone.localdate():
            errors['report_date'] = 'Ngày báo cáo không được nằm trong tương lai.'
        if self._state.adding and self.application_id and self.application.status != 'IN_PROGRESS':
            errors['application'] = 'Chỉ tạo báo cáo khi đang học việc.'
        if errors:
            raise ValidationError(errors)


class Evaluation(BaseModel):
    application = models.ForeignKey('applications.Application', on_delete=models.PROTECT)
    progress = models.ForeignKey(Progress, on_delete=models.PROTECT, null=True, blank=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    comment = models.TextField()
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    is_final = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['application'], condition=Q(is_final=True), name='evaluation_one_final_uq'),
            models.CheckConstraint(condition=Q(score__isnull=True)|Q(score__range=(0, 100)), name='evaluation_score_valid'),
        ]
        indexes = [models.Index(fields=['application', 'created_at'], name='evaluation_app_created_ix')]

    def clean(self):
        super().clean()
        errors = {}
        if not self.comment.strip():
            errors['comment'] = 'Không được để trống.'
        if self.application_id and self.reviewer_id and self.reviewer_id != self.application.opportunity.company.user_id:
            from apps.companies.staff_rbac import assigned
            if not assigned(self.reviewer, self.application, "MENTOR"):
                errors['reviewer'] = 'Chỉ doanh nghiệp sở hữu đơn mới được đánh giá.'
        if self.is_final and self.progress_id:
            errors['progress'] = 'Đánh giá cuối kỳ không gắn với một nhật ký.'
        if self.progress_id and self.application_id and self.progress.application_id != self.application_id:
            errors['progress'] = 'Báo cáo phải thuộc cùng đơn ứng tuyển.'
        if errors:
            raise ValidationError(errors)
