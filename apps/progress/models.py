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


class LearningPlan(BaseModel):
    application = models.OneToOneField("applications.Application", on_delete=models.PROTECT)
    goals = models.TextField("Mục tiêu", max_length=5000)
    milestones = models.TextField("Kế hoạch theo giai đoạn", max_length=5000)
    expected_result = models.TextField("Kết quả mong đợi", max_length=5000)


class LearningTask(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Chưa bắt đầu"
        DOING = "DOING", "Đang thực hiện"
        SUBMITTED = "SUBMITTED", "Chờ kiểm tra"
        REVISION = "REVISION", "Cần làm lại"
        DONE = "DONE", "Hoàn thành"
        CANCELLED = "CANCELLED", "Đã hủy"

    application = models.ForeignKey("applications.Application", on_delete=models.PROTECT, related_name="learning_tasks")
    title = models.CharField("Tên nhiệm vụ", max_length=200)
    description = models.TextField("Yêu cầu", max_length=5000)
    due_date = models.DateField("Hạn nộp")
    priority = models.CharField("Ưu tiên", max_length=10, choices=[("LOW", "Thấp"), ("NORMAL", "Bình thường"), ("HIGH", "Cao")], default="NORMAL")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)

    class Meta:
        ordering = ["due_date", "pk"]


class TaskSubmission(BaseModel):
    task = models.ForeignKey(LearningTask, on_delete=models.PROTECT, related_name="submissions")
    notes = models.TextField("Nội dung nộp", max_length=5000, blank=True)
    link = models.URLField("Liên kết kết quả", max_length=1000, blank=True)
    file_key = models.CharField(max_length=255, blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=12, choices=[("SUBMITTED", "Chờ kiểm tra"), ("REVISION", "Cần làm lại"), ("DONE", "Đã duyệt")], default="SUBMITTED")
    feedback = models.TextField(blank=True, max_length=5000)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-pk"]


def score_field(label):
    return models.PositiveSmallIntegerField(label, validators=[MaxValueValidator(10)])


class WeeklyEvaluation(BaseModel):
    application = models.ForeignKey("applications.Application", on_delete=models.PROTECT, related_name="weekly_evaluations")
    week = models.PositiveSmallIntegerField("Tuần", validators=[MinValueValidator(1), MaxValueValidator(104)])
    attitude = score_field("Thái độ (0–10)")
    quality = score_field("Chất lượng công việc (0–10)")
    skills = score_field("Kỹ năng chuyên môn (0–10)")
    progress = score_field("Tiến độ (0–10)")
    communication = score_field("Giao tiếp (0–10)")
    comment = models.TextField("Nhận xét", max_length=5000)
    improvement = models.TextField("Cần cải thiện", max_length=5000)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    @property
    def score(self):
        from decimal import Decimal
        return Decimal(self.attitude*25 + self.quality*30 + self.skills*20 + self.progress*15 + self.communication*10) / 10

    class Meta:
        ordering = ["week"]
        constraints = [
            models.UniqueConstraint(fields=["application", "week"], name="learning_week_unique"),
            models.CheckConstraint(condition=Q(week__range=(1, 104), attitude__lte=10, quality__lte=10,
                                               skills__lte=10, progress__lte=10, communication__lte=10),
                                   name="learning_week_scores_valid"),
        ]


class GuidanceSession(BaseModel):
    application = models.ForeignKey("applications.Application", on_delete=models.PROTECT, related_name="guidance_sessions")
    topic = models.CharField("Nội dung buổi hướng dẫn", max_length=200)
    starts_at = models.DateTimeField("Thời gian")
    location = models.CharField("Địa điểm / đường dẫn", max_length=255)
    cancelled = models.BooleanField(default=False)

    class Meta:
        ordering = ["starts_at", "pk"]
