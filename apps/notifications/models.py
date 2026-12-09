from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from core.models import BaseModel


class NotificationType(models.TextChoices):
    APPLICATION = "APPLICATION", "Ứng tuyển"
    MESSAGE = "MESSAGE", "Tin nhắn"
    INTERVIEW = "INTERVIEW", "Phỏng vấn"
    PROGRESS = "PROGRESS", "Tiến độ học việc"
    EVALUATION = "EVALUATION", "Đánh giá"
    SYSTEM = "SYSTEM", "Hệ thống"


class Notification(BaseModel):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    type = models.CharField(max_length=60)
    title = models.CharField(max_length=200)
    body = models.TextField()
    target_url = models.CharField(max_length=500, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['recipient', 'read_at'], name='notify_recipient_read_ix'), models.Index(fields=['recipient', 'created_at'], name='notify_recipient_created_ix')]

    def clean(self):
        super().clean()
        errors = {field: 'Không được để trống.' for field in ('type', 'title', 'body') if not getattr(self, field).strip()}
        if errors:
            raise ValidationError(errors)

    @property
    def is_read(self):
        return self.read_at is not None

    def get_type_display(self):
        return dict(NotificationType.choices).get(self.type, self.type)

    def __str__(self):
        return self.title
