"""Read-only profile access for authorized account administrators."""
from pathlib import PurePosixPath

from django.apps import apps
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse

from .audit import log_event


# Only these concrete fields may be served; no arbitrary file paths from requests.
PROFILE_MODELS = {"student": ("students", "StudentProfile"), "employer": ("companies", "CompanyProfile")}
FILE_FIELDS = {
    "student": {
        "avatar": ("StudentProfile", "avatar", "students/avatars/"),
        "cv": ("StudentCV", "file", "private/cv/"),
        "certificate": ("Certificate", "evidence", "private/certificates/"),
        "skill": ("StudentSkill", "evidence", "private/skills/"),
    },
    "employer": {
        "logo": ("CompanyProfile", "logo", "companies/logos/"),
        "legal": ("LegalDocument", "file", "private/legal/"),
    },
}
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
CONTENT_TYPES = {**IMAGE_TYPES, ".pdf": "application/pdf"}


def _file_type(field, prefix, file_kind):
    if not field or not field.name.startswith(prefix):
        return None
    ext = PurePosixPath(field.name).suffix.lower()
    if file_kind in ('avatar', 'logo'):
        return IMAGE_TYPES.get(ext)
    if file_kind == 'cv':
        return CONTENT_TYPES.get(ext) if ext == '.pdf' else None
    return CONTENT_TYPES.get(ext)


def _file_info(kind, account, file_kind, obj):
    _, attr, prefix = FILE_FIELDS[kind][file_kind]
    field = getattr(obj, attr)
    if not field:
        return None
    mime = _file_type(field, prefix, file_kind)
    return {
        "name": PurePosixPath(field.name).name,
        "available": bool(mime and field.storage.exists(field.name)),
        "is_image": mime in IMAGE_TYPES.values(),
        "url": reverse(f"accounts_admin:{kind}-profile-file", args=[account.pk, file_kind, obj.pk]),
    }


def _rows(kind, account, file_kind, objects):
    return [{"item": obj, "file": _file_info(kind, account, file_kind, obj)} for obj in objects]


def profile_context(kind, account):
    """Never create or modify a missing profile during administrative inspection."""
    app_label, model_name = PROFILE_MODELS[kind]
    try:
        model = apps.get_model(app_label, model_name)
    except LookupError:
        return {"profile": None}
    qs = model.objects.filter(user=account)
    if kind == "student":
        qs = qs.select_related("major__school")
    profile = qs.first()
    if not profile:
        return {"profile": None}
    ctx = {"profile": profile}
    if kind == "student":
        ctx.update(
            profile_image=_file_info(kind, account, "avatar", profile),
            cvs=_rows(kind, account, "cv", profile.studentcv_set.order_by("-is_current", "-created_at", "-pk")),
            certificates=_rows(kind, account, "certificate", profile.certificate_set.select_related("reviewed_by").order_by("-created_at", "-pk")),
            skills=_rows(kind, account, "skill", profile.studentskill_set.select_related("skill").order_by("skill__name", "pk")),
            preferences=profile.preference_set.select_related("position").order_by("-created_at", "-pk"),
        )
    else:
        ctx.update(
            profile_image=_file_info(kind, account, "logo", profile),
            documents=_rows(kind, account, "legal", profile.legaldocument_set.select_related("reviewed_by").order_by("-created_at", "-pk")),
        )
    return ctx


def serve_profile_file(request, kind, account, file_kind, file_id):
    """Scope every file lookup to the selected account, in addition to the view's RBAC."""
    spec = FILE_FIELDS[kind].get(file_kind)
    if not spec:
        raise Http404
    model_name, field_name, prefix = spec
    app_label, profile_model = PROFILE_MODELS[kind]
    try:
        model = apps.get_model(app_label, model_name)
    except LookupError:
        raise Http404 from None
    if model_name == profile_model:
        owner = {"user": account}
    elif kind == "student":
        owner = {"student__user": account}
    else:
        owner = {"company__user": account}
    obj = get_object_or_404(model, pk=file_id, **owner)
    field = getattr(obj, field_name)
    mime = _file_type(field, prefix, file_kind)
    if not mime:
        raise Http404
    try:
        stream = field.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("Tệp không còn trong bộ lưu trữ.") from None
    response = FileResponse(
        stream, content_type=mime, as_attachment=request.GET.get("download") == "1",
        filename=PurePosixPath(field.name).name,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    log_event("admin_profile_file_viewed", actor=request.user, target=obj, request=request, file_kind=file_kind)
    return response
