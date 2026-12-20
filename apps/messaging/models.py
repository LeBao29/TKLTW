from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, F
from django.db.models.signals import post_delete
from django.dispatch import receiver
from .attachments import PREFIX, attachment_mime
from core.models import BaseModel

class Message(BaseModel):
    application = models.ForeignKey('applications.Application', on_delete=models.PROTECT)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='sent_application_messages')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='received_application_messages')
    body = models.TextField(blank=True)
    attachment = models.CharField(max_length=255, blank=True)
    attachment_name = models.CharField(max_length=255, blank=True)
    attachment_size = models.PositiveIntegerField(default=0)
    read_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    recalled_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ("created_at", "pk")
        constraints = [models.CheckConstraint(condition=~Q(sender=F('recipient')), name='message_distinct_parties')]
        indexes = [models.Index(fields=['application','created_at'], name='message_app_created_ix'), models.Index(fields=['recipient','read_at'], name='message_recipient_read_ix')]
    @property
    def is_read(self):
        return self.read_at is not None

    @property
    def attachment_is_image(self):
        return bool(self.attachment and attachment_mime(self.attachment).startswith("image/"))

    def clean(self):
        super().clean()
        if self.recalled_at:
            if self.body or self.attachment or self.attachment_name or self.attachment_size:
                raise ValidationError({'body': 'Recalled messages must not retain content.'})
        elif not self.body.strip() and not self.attachment:
            raise ValidationError({'body':'Message must not be blank.'})
        if self.application_id and self.sender_id and self.recipient_id:
            parties = {self.application.student.user_id, self.application.opportunity.company.user_id}
            errors = {}
            from apps.companies.models import CompanyStaffGrant
            parties.update(CompanyStaffGrant.objects.filter(
                company=self.application.opportunity.company, role="INTAKE"
            ).values_list("user_id", flat=True))
            if self.application.student.user_id not in (self.sender_id, self.recipient_id):
                errors["sender"] = "A student must participate."
            if self.sender_id not in parties:
                errors['sender'] = 'Sender must be an application party.'
            if self.recipient_id not in parties:
                errors['recipient'] = 'Recipient must be an application party.'
            if self.sender_id == self.recipient_id:
                errors['recipient'] = 'Sender and recipient must be distinct.'
            if errors:
                raise ValidationError(errors)


@receiver(post_delete, sender=Message)
def delete_message_attachment(sender, instance, using, **kwargs):
    """Keep DB-backed bytes and message deletion in the same transaction."""
    if instance.attachment and instance.attachment.startswith(PREFIX):
        from apps.mediafiles.models import StoredFile
        StoredFile.objects.using(using).filter(pk=instance.attachment).delete()
