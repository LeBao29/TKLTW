
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Max
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.views import get_owned_application

from .forms import MessageForm
from .attachments import PREFIX, attachment_mime
from .retention import active_messages
from .services import (
    can_send_message,
    get_conversation,
    get_unread_message_count,
    mark_conversation_as_read,
    send_message,
)


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def conversation(request, application_id):

    application = get_owned_application(
        request,
        application_id,
    )

    is_student = request.user.role == UserRole.STUDENT

    form = MessageForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        try:
            send_message(
                actor=request.user,
                application_id=application.pk,
                body=form.cleaned_data["body"],
                attachment=form.cleaned_data["attachment"],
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

    if request.headers.get("X-Chat-Request") == "read":
        return HttpResponse(status=204)

    messages.success(
        request,
        "Đã đánh dấu tin nhắn là đã đọc.",
    )

    return redirect(
        "messaging:conversation",
        application_id=application.pk,
    )


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET"])
def updates(request, application_id):
    application = get_owned_application(request, application_id)
    if request.GET.get("user") != str(request.user.pk):
        return HttpResponse(status=403)

    qs = active_messages(application)
    # New messages and read receipts both change this signature.
    stats = qs.aggregate(total=Count("pk"), last=Max("pk"), seen=Count("read_at"))
    version = "{total}-{last}-{seen}".format(**stats)
    if request.GET.get("version") == version:
        return HttpResponse(status=204)

    rows = list(qs.select_related("sender").order_by("created_at", "pk"))
    html = render_to_string("messaging/_messages.html", {"conversation_messages": rows}, request=request)
    return JsonResponse({
        "version": version,
        "html": html,
        "unread": sum(m.recipient_id == request.user.pk and not m.is_read for m in rows),
    })


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET"])
def attachment_download(request, application_id, message_id):
    """Serve only an unexpired attachment belonging to the current conversation."""
    application = get_owned_application(request, application_id)
    item = get_object_or_404(
        active_messages(application).exclude(attachment=""),
        pk=message_id,
    )
    if request.user.pk not in (item.sender_id, item.recipient_id) or not item.attachment.startswith(PREFIX):
        raise Http404("Không tìm thấy tệp.")
    from apps.mediafiles.storage import DatabaseStorage
    try:
        handle = DatabaseStorage().open(item.attachment, "rb")
    except OSError as exc:
        raise Http404("Tệp không còn trong kho lưu trữ.") from exc
    preview = request.GET.get("preview") == "1" and item.attachment_is_image
    response = FileResponse(
        handle, as_attachment=not preview,
        filename=item.attachment_name,
        content_type=attachment_mime(item.attachment),
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
