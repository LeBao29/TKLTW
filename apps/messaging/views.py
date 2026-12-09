
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.views import get_owned_application

from .forms import MessageForm
from .services import (
    can_send_message,
    get_conversation,
    get_unread_message_count,
    mark_conversation_as_read,
    send_message,
)


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def conversation(request, application_id):

    application = get_owned_application(
        request,
        application_id,
    )

    is_student = request.user.role == UserRole.STUDENT

    form = MessageForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        try:
            send_message(
                actor=request.user,
                application_id=application.pk,
                body=form.cleaned_data["body"],
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        else:
            return redirect(
                "messaging:conversation",
                application_id=application.pk,
            )

    context = {
        "application": application,
        "conversation_messages": get_conversation(
            user=request.user,
            application_id=application.pk,
        ),
        "unread_count": get_unread_message_count(
            user=request.user,
            application_id=application.pk,
        ),
        "form": form,
        "can_send": can_send_message(
            application=application,
            user=request.user,
        ),
        "is_student": is_student,
        "layout": (
            "layouts/student.html"
            if is_student
            else "layouts/employer.html"
        ),
    }

    return render(
        request,
        "messaging/conversation.html",
        context,
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_POST
def mark_read(request, application_id):

    application = get_owned_application(
        request,
        application_id,
    )

    mark_conversation_as_read(
        user=request.user,
        application_id=application.pk,
    )

    messages.success(
        request,
        "Đã đánh dấu tin nhắn là đã đọc.",
    )

    return redirect(
        "messaging:conversation",
        application_id=application.pk,
    )
