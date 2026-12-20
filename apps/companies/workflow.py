"""Per-company work queues and transactional handoffs."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.applications.models import Application
from apps.applications.services import change_application_status
from apps.interviews.forms import InterviewScheduleForm
from apps.interviews.models import Interview
from apps.interviews.services import schedule_interview, update_interview_status
from apps.opportunities.models import Opportunity
from apps.progress.forms import EvaluationForm, CompletionForm
from apps.progress.services import create_evaluation, complete_learning
from .models import CompanyStaffGrant, CompanyProfile, CompanyStaffRole as Role
from .staff_rbac import available, notify_staff


def number(value):
    if not value or not value.isascii() or not value.isdigit() or len(value) > 18:
        raise Http404
    return int(value)


def memberships(user):
    return CompanyStaffGrant.objects.filter(
        user=user, active=True, company__status="VERIFIED",
        company__user__is_active=True, company__user__status="ACTIVE",
        role__in=[Role.INTAKE, Role.RECRUITER, Role.INTERVIEWER, Role.MENTOR],
    ).select_related("company")


def queue(company, role, grant):
    base = Application.objects.filter(opportunity__company=company).select_related(
        "student", "opportunity", "mentor__user", "recruiter__user")
    if role == Role.INTAKE:
        base = base.filter(status="SUBMITTED")
    elif role == Role.RECRUITER:
        base = base.filter(recruiter=grant, status__in=["REVIEWING", "INTERVIEW", "ACCEPTED"])
    elif role == Role.INTERVIEWER:
        base = base.filter(status="INTERVIEW", interview__interviewer=grant,
                           interview__status__in=["PENDING", "CONFIRMED"])
    elif role == Role.MENTOR:
        base = base.filter(mentor=grant, status__in=["ACCEPTED", "IN_PROGRESS", "COMPLETED"])
    elif role == Role.OWNER:
        base = base.filter(status__in=["SUBMITTED", "REVIEWING", "INTERVIEW", "ACCEPTED", "IN_PROGRESS"])
    else:
        raise PermissionDenied
    return base.order_by("-submitted_at", "-pk")


def workspace(user, query):
    owner = CompanyProfile.objects.filter(user=user, status="VERIFIED").first()
    tabs = [(g.company, g.role, g) for g in memberships(user).order_by("pk")]
    if owner:
        tabs.insert(0, (owner, Role.OWNER, None))
    context = {"tabs": [(c, Role(r)) for c, r, _ in tabs], "owner": owner}
    for company, role, grant in tabs:
        if query.get("role", role) != role or query.get("company", str(company.pk)) != str(company.pk):
            continue
        rows = list(queue(company, role, grant).prefetch_related("interview_set__interviewer__user"))
        for app in rows:
            app.meeting = next((i for i in app.interview_set.all()
                                if i.status in ("PENDING", "CONFIRMED")
                                and (role != Role.INTERVIEWER or i.interviewer_id == grant.pk)), None)
            if role == Role.MENTOR and app.status == "IN_PROGRESS":
                app.feedback = EvaluationForm(application=app, auto_id=f"entry_{app.pk}_%s")
                app.final = CompletionForm(auto_id=f"final_{app.pk}_%s")
            if role in (Role.OWNER, Role.RECRUITER):
                app.schedule = InterviewScheduleForm(auto_id=f"schedule_{app.pk}_%s")
        if role == Role.INTAKE:
            context["chat_rows"] = Application.objects.filter(opportunity__company=company).exclude(
                status="SUBMITTED").select_related("student", "opportunity").order_by("-updated_at")
        context.update(company=company, role=Role(role), rows=rows, now=timezone.now(),
                       recruiters=available(company, Role.RECRUITER),
                       interviewers=available(company, Role.INTERVIEWER),
                       mentors=available(company, Role.MENTOR))
        break
    return context


def cleaned(form):
    if not form.is_valid():
        raise ValidationError([str(e) for errors in form.errors.values() for e in errors])
    return form.cleaned_data


@transaction.atomic
def perform(user, data):
    role, action = data.get("role"), data.get("action")
    company = get_object_or_404(CompanyProfile, pk=number(data.get("company")), status="VERIFIED")
    grant = None
    if role == Role.OWNER:
        if company.user_id != user.pk:
            raise PermissionDenied
    else:
        grant = get_object_or_404(memberships(user), company=company, role=role)
    pk = number(data.get("application"))
    work = queue(company, role, grant)
    candidate = get_object_or_404(work, pk=pk)
    Opportunity.objects.select_for_update().get(pk=candidate.opportunity_id)
    Application.objects.select_for_update().get(pk=pk)
    if grant:
        get_object_or_404(memberships(user).select_for_update(of=("self",)), pk=grant.pk)
    app = get_object_or_404(work, pk=pk)
    args = dict(actor=user, application_id=pk)
    reason = data.get("reason", "").strip()[:2000]

    # A decision submitted from an old calendar must not apply to a replacement appointment.
    if role == Role.INTERVIEWER and action in ("hire", "reject") and (data.get("meeting") or data.get("return_to") == "calendar"):
        meeting = get_object_or_404(Interview.objects.select_for_update(), application=app,
                                    interviewer=grant, pk=number(data.get("meeting")),
                                    status="CONFIRMED", starts_at__lte=timezone.now())

    def target(kind):
        return get_object_or_404(available(company, kind).select_for_update(of=("self",)),
                                 pk=number(data.get("target")))

    def handoff(field, kind, title):
        person = target(kind)
        setattr(app, field, person)
        app.save(update_fields=[field, "updated_at"])
        notify_staff(app, kind, title, person.pk)

    if action == "forward" and role in (Role.INTAKE, Role.OWNER) and app.status in ("SUBMITTED", "REVIEWING", "INTERVIEW"):
        if app.status == "SUBMITTED":
            change_application_status(**args, new_status="REVIEWING", reason=reason or "Đạt sơ duyệt")
        handoff("recruiter", Role.RECRUITER, "Hồ sơ cần xử lý")
    elif action == "reject" and ((role == Role.INTAKE and app.status == "SUBMITTED") or
                                 (role == Role.RECRUITER and app.status == "REVIEWING") or
                                 role == Role.INTERVIEWER):
        if not reason:
            raise ValidationError("Vui lòng nhập lý do từ chối.")
        change_application_status(**args, new_status="REJECTED", reason=reason)
    elif action in ("schedule", "assign") and role in (Role.OWNER, Role.RECRUITER) and app.status in ("REVIEWING", "INTERVIEW"):
        person = target(Role.INTERVIEWER)
        if action == "schedule":
            meeting = schedule_interview(**args, **cleaned(InterviewScheduleForm(data)))
        else:
            meeting = get_object_or_404(Interview, application=app, pk=number(data.get("meeting")),
                                        status__in=["PENDING", "CONFIRMED"])
        if Interview.objects.filter(interviewer=person, starts_at=meeting.starts_at,
                                    status__in=["PENDING", "CONFIRMED"]).exclude(pk=meeting.pk).exists():
            raise ValidationError("Nhân viên đã có lịch vào giờ này.")
        meeting.interviewer = person
        meeting.save(update_fields=["interviewer", "updated_at"])
        notify_staff(app, Role.INTERVIEWER, "Bạn được phân công phỏng vấn", person.pk)
    elif action == "cancel" and role in (Role.OWNER, Role.RECRUITER) and app.status == "INTERVIEW":
        meeting = get_object_or_404(Interview, application=app, pk=number(data.get("meeting")))
        update_interview_status(**args, interview_id=meeting.pk, new_status="CANCELLED")
    elif action == "hire" and role == Role.INTERVIEWER:
        if not data.get("target"):
            raise ValidationError("Cần chọn người hướng dẫn học việc.")
        person = target(Role.MENTOR)
        change_application_status(**args, new_status="ACCEPTED", reason=reason)
        app.mentor = person
        app.save(update_fields=["mentor", "updated_at"])
        notify_staff(app, Role.MENTOR, "Bạn được giao hướng dẫn sinh viên", person.pk)
    elif action == "mentor" and role in (Role.OWNER, Role.RECRUITER) and app.status in ("ACCEPTED", "IN_PROGRESS"):
        handoff("mentor", Role.MENTOR, "Bạn được giao hướng dẫn sinh viên")
    elif action == "start" and role == Role.MENTOR and app.status == "ACCEPTED":
        change_application_status(**args, new_status="IN_PROGRESS")
    elif action == "evaluate" and role == Role.MENTOR and app.status == "IN_PROGRESS":
        values = cleaned(EvaluationForm(data, application=app))
        create_evaluation(**args, comment=values["comment"], score=values["score"],
                          progress_id=getattr(values["progress"], "pk", None))
    elif action == "complete" and role == Role.MENTOR and app.status == "IN_PROGRESS":
        values = cleaned(CompletionForm(data))
        complete_learning(**args, comment=values["comment"], score=values["score"])
    else:
        raise PermissionDenied
