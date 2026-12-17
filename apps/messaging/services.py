
"""Business services for application conversations."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserRole, UserStatus
from apps.applications.models import ApplicationStatus
from apps.applications.services import get_accessible_application
from apps.companies.models import CompanyStatus
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification

from .models import Message
from .attachments import store_attachment
from .retention import active_messages


MAX_MESSAGE_LENGTH = 3000

CLOSED_STATUSES = {
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
    ApplicationStatus.CANCELLED,
    ApplicationStatus.COMPLETED,
}


def get_conversation(*, user, application_id):
    """Return messages belonging to an accessible application."""

    application = get_accessible_application(
        user=user,
        application_id=application_id,
    )

    return active_messages(application).select_related(
        "sender",
        "recipient",
    ).order_by("created_at", "pk")


def get_message_recipient(*, application, user):
    """Determine the other participant."""

    if user.role == UserRole.STUDENT:
        return application.opportunity.company.user

    return application.student.user


def can_send_message(*, application, user):
    """Check whether the conversation accepts new messages."""

    if application.status in CLOSED_STATUSES:
        return False

    if application.opportunity.company.status != CompanyStatus.VERIFIED:
        return False

    recipient = get_message_recipient(
        application=application,
        user=user,
    )

    return (
        recipient.is_active
        and recipient.status == UserStatus.ACTIVE
    )


@transaction.atomic
def send_message(*, actor, application_id, body="", attachment=None):
    """MD064 and MD071: Send a message and notify the recipient."""

    application = get_accessible_application(
        user=actor,
        application_id=application_id,
    )

    application = type(application).objects.select_for_update().get(
        pk=application.pk
    )

    if not can_send_message(
        application=application,
        user=actor,
    ):
        raise ValidationError(
            "Cuộc trò chuyện hiện không cho phép gửi tin nhắn."
        )

    body = (body or "").strip()

    if not body and attachment is None:
        raise ValidationError(
            "Vui lòng nhập tin nhắn hoặc chọn tệp."
        )

    if len(body) > MAX_MESSAGE_LENGTH:
        raise ValidationError(
            "Tin nhắn không được vượt quá 3000 ký tự."
        )

    recipient = get_message_recipient(
        application=application,
        user=actor,
    )

    message = Message(
        application=application,
        sender=actor,
        recipient=recipient,
        body=body,
    )

    if attachment is not None:
        message.attachment, message.attachment_name, message.attachment_size = store_attachment(attachment)

    message.full_clean()
    message.save()

    create_notification(
        recipient=recipient,
        notification_type=NotificationType.MESSAGE,
        title="Bạn có tin nhắn mới",
        body=(
            f"Bạn có tin nhắn mới liên quan đến "
            f"cơ hội '{application.opportunity.title}'."
        ),
        target_url=reverse(
            "messaging:conversation",
            kwargs={"application_id": application.pk},
        ),
    )

    return message


def get_unread_message_count(*, user, application_id):
    """Count unread messages addressed to the current user."""

    return get_conversation(
        user=user,
        application_id=application_id,
    ).filter(
        recipient=user,
        read_at__isnull=True,
    ).count()


@transaction.atomic
def mark_conversation_as_read(*, user, application_id):
    """Mark only messages received by the current user."""

    now = timezone.now()

    return get_conversation(
        user=user,
        application_id=application_id,
    ).filter(
        recipient=user,
        read_at__isnull=True,
    ).update(
        read_at=now,
        updated_at=now,
    )
