"""Application-scoped candidate profile and private evidence for hiring staff."""
from pathlib import PurePosixPath

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.accounts.audit import log_event
from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.models import Application
from apps.students.models import Certificate, StudentSkill
from .models import CompanyStaffRole as Role
from .workflow import memberships, queue
from .staff_rbac import intake_grants

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def candidate_application(user, application_id):
    """Check the current assignment on every page and file request."""
    owner_app = Application.objects.filter(
        pk=application_id, opportunity__company__user=user,
        opportunity__company__status="VERIFIED",
    ).select_related("student__user", "student__major__school", "opportunity__company").first()
    if owner_app:
        return owner_app
    for grant in memberships(user).filter(role__in=[Role.INTAKE, Role.RECRUITER, Role.INTERVIEWER]):
        app = queue(grant.company, grant.role, grant).filter(pk=application_id).select_related(
            "student__user", "student__major__school", "opportunity__company").first()
        if app:
            return app
    raise Http404


def file_mime(field, kind):
    prefixes = {"avatar": "students/avatars/", "certificate": "private/certificates/", "skill": "private/skills/"}
    if not field or not field.name.startswith(prefixes[kind]):
        return None
    ext = PurePosixPath(field.name).suffix.lower()
    if kind != "avatar" and ext == ".pdf":
        return "application/pdf"
    return IMAGE_TYPES.get(ext)


def file_info(app, obj, kind, field):
    mime = file_mime(field, kind)
    if not field:
        return None
    return {
        "name": PurePosixPath(field.name).name,
        "available": bool(mime and field.storage.exists(field.name)),
        "url": reverse("companies:candidate-file", args=[app.pk, kind, obj.pk]),
    }


@role_required(UserRole.EMPLOYER)
@require_safe
@cache_control(private=True, no_store=True)
def candidate_profile(request, application_id):
    app = candidate_application(request.user, application_id)
    student = app.student
    return render(request, "companies/candidate_profile.html", {
        "application": app,
        "can_chat": intake_grants(request.user).filter(company_id=app.opportunity.company_id).exists(),
        "student": student,
        "avatar": file_info(app, student, "avatar", student.avatar),
        "certificates": [
            (cert, file_info(app, cert, "certificate", cert.evidence))
            for cert in student.certificate_set.order_by("-created_at", "-pk")
        ],
        "skills": [
            (skill, file_info(app, skill, "skill", skill.evidence))
            for skill in student.studentskill_set.select_related("skill").order_by("skill__name")
        ],
    })


@role_required(UserRole.EMPLOYER)
@require_safe
@cache_control(private=True, no_store=True)
def candidate_file(request, application_id, file_kind, file_id):
    app = candidate_application(request.user, application_id)
    student = app.student
    if file_kind == "avatar" and file_id == student.pk:
        obj, field = student, student.avatar
    elif file_kind == "certificate":
        obj = get_object_or_404(Certificate, pk=file_id, student=student)
        field = obj.evidence
    elif file_kind == "skill":
        obj = get_object_or_404(StudentSkill, pk=file_id, student=student)
        field = obj.evidence
    else:
        raise Http404
    mime = file_mime(field, file_kind)
    if not mime:
        raise Http404
    try:
        stream = field.open("rb")
    except OSError:
        raise Http404("Tệp không còn trong bộ lưu trữ.") from None
    response = FileResponse(stream, content_type=mime,
                            as_attachment=request.GET.get("download") == "1",
                            filename=PurePosixPath(field.name).name)
    response["X-Content-Type-Options"] = "nosniff"
    log_event("candidate_file_viewed", actor=request.user, target=obj, request=request,
              application_id=app.pk, file_kind=file_kind)
    return response
