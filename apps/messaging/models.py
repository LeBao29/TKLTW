from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, F
from core.models import BaseModel

class Message(BaseModel):
    application = models.ForeignKey('applications.Application', on_delete=models.PROTECT)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='sent_application_messages')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='received_application_messages')
    body = models.TextField()
    read_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=~Q(sender=F('recipient')), name='message_distinct_parties')]
        indexes = [models.Index(fields=['application','created_at'], name='message_app_created_ix'), models.Index(fields=['recipient','read_at'], name='message_recipient_read_ix')]
    @property
    def is_read(self):
        return self.read_at is not None

    def clean(self):
        super().clean()
        if not self.body.strip():
            raise ValidationError({'body':'Message must not be blank.'})
        if self.application_id and self.sender_id and self.recipient_id:
            parties = {self.application.student.user_id, self.application.opportunity.company.user_id}
            errors = {}
            if self.sender_id not in parties:
                errors['sender'] = 'Sender must be an application party.'
            if self.recipient_id not in parties:
                errors['recipient'] = 'Recipient must be an application party.'
            if self.sender_id == self.recipient_id:
                errors['recipient'] = 'Sender and recipient must be distinct.'
            if errors:
                raise ValidationError(errors)
