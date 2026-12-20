
"""Business services for application conversations."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Max, Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserRole, UserStatus
from apps.applications.models import Application, ApplicationStatus
from apps.applications.services import get_accessible_application as owned_application
from apps.companies.models import CompanyStatus
from apps.companies.staff_rbac import intake_grants
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification

from .models import Message
from .attachments import PREFIX, store_attachment
from .retention import active_messages


def get_accessible_application(*, user, application_id):
    if getattr(user, "is_employer", False):
        if not user.can_login:
            raise PermissionDenied
        return Application.objects.get(
            pk=application_id,
            opportunity__company_id__in=intake_grants(user).values("company_id"),
        )
    return owned_application(user=user, application_id=application_id)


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


def inbox_applications(user):
    """Every accessible application, including newly submitted ones without any messages."""
    if user.role == UserRole.STUDENT:
        applications = Application.objects.filter(student__user=user)
    elif user.role == UserRole.EMPLOYER:
        grants = intake_grants(user)
        if not grants.exists():
            raise PermissionDenied
        applications = Application.objects.filter(opportunity__company_id__in=grants.values("company_id"))
    else:
        raise PermissionDenied
    from .retention import RETENTION
    recent = Q(message__created_at__gt=timezone.now() - RETENTION)
    unread = recent & Q(message__recipient=user, message__read_at__isnull=True, message__recalled_at__isnull=True)
    return applications.select_related("student", "opportunity__company").annotate(
        unread_messages=Count("message", filter=unread),
        last_message_at=Max("message__created_at", filter=recent),
    ).order_by("-unread_messages", "-updated_at", "-pk")


def get_message_recipient(*, application, user):
    """Determine the other participant."""

    if user.role == UserRole.STUDENT:
        from apps.companies.staff_rbac import available
        grants = available(application.opportunity.company, "INTAKE").order_by("pk")
        last_sender = active_messages(application).filter(
            sender_id__in=grants.values("user_id"), recipient=user, recalled_at__isnull=True,
        ).order_by("-created_at", "-pk").values_list("sender_id", flat=True).first()
        grant = grants.filter(user_id=last_sender).first() if last_sender else None
        grant = grant or grants.first()
        return grant.user if grant else None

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
        recipient is not None and recipient.is_active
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
        recalled_at__isnull=True,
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
        recalled_at__isnull=True,
    ).update(
        read_at=now,
        updated_at=now,
    )


def _locked_sent_message(*, actor, application_id, message_id):
    """Check conversation ownership and lock the application then its message."""
    application = get_accessible_application(user=actor, application_id=application_id)
    application = Application.objects.select_for_update().get(pk=application.pk)
    item = active_messages(application).select_for_update().get(pk=message_id)
    if item.sender_id != actor.pk:
        raise PermissionDenied("Bạn chỉ có thể thao tác với tin nhắn của mình.")
    return application, item


@transaction.atomic
def edit_message(*, actor, application_id, message_id, body):
    application, item = _locked_sent_message(actor=actor, application_id=application_id, message_id=message_id)
    if item.recalled_at:
        raise ValidationError("Tin nhắn đã thu hồi không thể chỉnh sửa.")
    if not can_send_message(application=application, user=actor):
        raise ValidationError("Cuộc trò chuyện hiện không cho phép chỉnh sửa nội dung.")
    body = (body or "").strip()
    if len(body) > MAX_MESSAGE_LENGTH:
        raise ValidationError("Tin nhắn không được vượt quá 3000 ký tự.")
    if not body and not item.attachment:
        raise ValidationError("Tin nhắn không được để trống.")
    if item.body == body:
        return item
    item.body = body
    item.edited_at = timezone.now()
    item.full_clean()
    item.save(update_fields=["body", "edited_at", "updated_at"])
    return item


@transaction.atomic
def recall_message(*, actor, application_id, message_id):
    """Erase the payload for both parties, preserving only a temporary tombstone."""
    _, item = _locked_sent_message(actor=actor, application_id=application_id, message_id=message_id)
    if item.recalled_at:
        return item
    key = item.attachment
    item.body = ""
    item.attachment = ""
    item.attachment_name = ""
    item.attachment_size = 0
    item.recalled_at = timezone.now()
    item.full_clean()
    item.save(update_fields=["body", "attachment", "attachment_name", "attachment_size",
                             "recalled_at", "updated_at"])
    if key and key.startswith(PREFIX):
        from apps.mediafiles.models import StoredFile
        StoredFile.objects.filter(pk=key).delete()
    return item
