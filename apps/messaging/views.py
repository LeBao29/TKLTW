
from django.contrib import messages
from django.core.exceptions import ValidationError
from hashlib import sha256
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from apps.accounts.models import UserRole
from apps.applications.models import Application
from apps.accounts.permissions import role_required
from .services import get_accessible_application


def get_owned_application(request, application_id):
    try:
        return get_accessible_application(user=request.user, application_id=application_id)
    except Application.DoesNotExist as exc:
        raise Http404 from exc


from .forms import MessageForm
from .models import Message
from .attachments import PREFIX, attachment_mime
from .retention import active_messages
from .services import (
    can_send_message,
    inbox_applications,
    edit_message,
    recall_message,
    get_conversation,
    get_unread_message_count,
    mark_conversation_as_read,
    send_message,
)


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET"])
def inbox(request):
    from django.core.paginator import Paginator
    is_student = request.user.role == UserRole.STUDENT
    page = Paginator(inbox_applications(request.user), 25).get_page(request.GET.get("page"))
    return render(request, "messaging/inbox.html", {
        "page": page, "is_student": is_student,
        "layout": "layouts/student.html" if is_student else "layouts/employer.html",
    })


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

    rows = list(active_messages(application).select_related("sender").order_by("created_at", "pk"))
    can_send = can_send_message(application=application, user=request.user)
    # Hash every row's revision, not just counts; editing or recalling older rows
    # must invalidate the poll even when the number of messages is unchanged.
    version = sha256(repr((can_send, [
        (m.pk, m.updated_at, m.edited_at, m.recalled_at, m.read_at) for m in rows
    ])).encode()).hexdigest()
    if request.GET.get("version") == version:
        return HttpResponse(status=204)

    html = render_to_string("messaging/_messages.html", {
        "conversation_messages": rows, "can_send": can_send,
    }, request=request)
    return JsonResponse({
        "version": version,
        "html": html,
        "unread": sum(m.recipient_id == request.user.pk and not m.is_read and not m.recalled_at for m in rows),
        "can_send": can_send,
    })


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET"])
def attachment_download(request, application_id, message_id):
    """Serve only an unexpired attachment belonging to the current conversation."""
    application = get_owned_application(request, application_id)
    item = get_object_or_404(
        active_messages(application).filter(recalled_at__isnull=True).exclude(attachment=""),
        pk=message_id,
    )
    if not item.attachment.startswith(PREFIX):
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


def _mutate_message(request, application_id, message_id, operation):
    ajax = request.headers.get("X-Chat-Request") == "mutate"
    try:
        kwargs = dict(actor=request.user, application_id=application_id, message_id=message_id)
        if operation is edit_message:
            kwargs["body"] = request.POST.get("body", "")
        operation(**kwargs)
    except (Application.DoesNotExist, Message.DoesNotExist) as exc:
        raise Http404("Không tìm thấy tin nhắn.") from exc
    except ValidationError as exc:
        if ajax:
            return JsonResponse({"error": " ".join(exc.messages)}, status=400)
        messages.error(request, " ".join(exc.messages))
    else:
        if ajax:
            return HttpResponse(status=204)
        messages.success(request, "Đã chỉnh sửa tin nhắn." if operation is edit_message else "Đã thu hồi tin nhắn.")
    return redirect("messaging:conversation", application_id=application_id)


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_POST
def edit(request, application_id, message_id):
    return _mutate_message(request, application_id, message_id, edit_message)


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_POST
def recall(request, application_id, message_id):
    return _mutate_message(request, application_id, message_id, recall_message)
