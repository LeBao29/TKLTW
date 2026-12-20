
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from urllib.parse import urlencode
from datetime import date, datetime, time, timedelta
from apps.opportunities.models import Opportunity
from django.views.decorators.http import require_POST, require_http_methods

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.services import can_hire_application, with_hire_availability, HIRABLE_STATUSES
from apps.applications.models import Application
from apps.applications.views import get_owned_application

from .forms import InterviewScheduleForm, InterviewStatusForm
from .models import Interview, InterviewStatus
from .services import (
    ACTIVE_INTERVIEW_STATUSES,
    can_schedule_interview,
    SCHEDULABLE_APPLICATION_STATUSES,
    get_interviews,
    schedule_interview,
    update_interview_status,
)


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET"])
def interview_list(request, application_id):

    application = get_owned_application(
        request,
        application_id,
    )

    is_student = request.user.role == UserRole.STUDENT

    interviews = get_interviews(
        user=request.user,
        application_id=application.pk,
    )

    can_schedule = not is_student and can_schedule_interview(application)

    return render(
        request,
        "interviews/list.html",
        {
            "application": application,
            "interviews": interviews,
            "is_student": is_student,
            "can_schedule": can_schedule,
            "can_hire": not is_student and can_hire_application(application),
            "now": timezone.now(),
            "layout": (
                "layouts/student.html"
                if is_student
                else "layouts/employer.html"
            ),
        },
    )


@role_required(UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def interview_schedule(request, application_id):

    application = get_owned_application(
        request,
        application_id,
    )

    # The URL remains usable for an owned application; invalid states get an
    # explanatory page, not a form that cannot succeed.
    if not can_schedule_interview(application):
        messages.info(request, "Đơn chưa đủ điều kiện tạo lịch hoặc đã có lịch đang hoạt động.")
        return redirect("interviews:list", application_id=application.pk)

    form = InterviewScheduleForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        try:
            interview = schedule_interview(
                actor=request.user,
                application_id=application.pk,
                **form.cleaned_data,
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        else:
            messages.success(
                request,
                "Đã gửi lịch phỏng vấn cho sinh viên.",
            )

            # Open the precise week of the newly created interview.
            query = urlencode({"week": timezone.localdate(interview.starts_at).isoformat(),
                               "job": application.opportunity_id})
            return redirect(f"{reverse('interviews:employer-calendar')}?{query}")

    return render(
        request,
        "interviews/schedule.html",
        {
            "application": application,
            "form": form,
        },
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_POST
def interview_update_status(
    request,
    application_id,
    interview_id,
):

    application = get_owned_application(
        request,
        application_id,
    )

    form = InterviewStatusForm(request.POST)

    if form.is_valid():

        try:
            update_interview_status(
                actor=request.user,
                application_id=application.pk,
                interview_id=interview_id,
                new_status=form.cleaned_data["new_status"],
            )

        except Interview.DoesNotExist as exc:
            raise Http404(
                "Không tìm thấy lịch phỏng vấn."
            ) from exc

        except ValidationError as exc:
            messages.error(
                request,
                " ".join(exc.messages),
            )

        else:
            messages.success(
                request,
                "Cập nhật lịch phỏng vấn thành công.",
            )

    else:
        messages.error(
            request,
            "Trạng thái không hợp lệ.",
        )

    return redirect(
        "interviews:list",
        application_id=application.pk,
    )


@role_required(UserRole.EMPLOYER)
@require_http_methods(["GET"])
def employer_calendar(request):
    """Owners see their company; interviewers see only their assigned appointments."""
    from apps.companies.models import CompanyProfile, CompanyStaffRole
    from apps.companies.staff_rbac import active_grants, available
    is_owner = CompanyProfile.objects.filter(user=request.user).exists()
    grant_ids = set(active_grants(CompanyStaffRole.INTERVIEWER).filter(user=request.user).values_list("pk", flat=True))
    if not is_owner and not grant_ids:
        raise PermissionDenied
    today = timezone.localdate()
    try:
        requested = date.fromisoformat(request.GET.get("week", ""))
        # Limit arithmetic to dates well within the supported range.
        if not 1900 <= requested.year <= 9998:
            requested = today
    except ValueError:
        requested = today
    start = requested - timedelta(days=requested.weekday())
    end = start + timedelta(days=7)
    tz = timezone.get_current_timezone()
    start_at = timezone.make_aware(datetime.combine(start, time.min), tz)
    end_at = timezone.make_aware(datetime.combine(end, time.min), tz)
    scoped = Interview.objects.filter(
        Q(application__opportunity__company__user=request.user)
        | Q(interviewer_id__in=grant_ids, interviewer__company_id=F("application__opportunity__company_id"))
    )
    jobs = Opportunity.objects.filter(
        Q(company__user=request.user) | Q(pk__in=scoped.values("application__opportunity_id"))
    ).order_by("title", "pk")
    selected_job = None
    job_id = request.GET.get("job", "")
    if job_id:
        try:
            job_pk = int(job_id)
            if not 0 < job_pk <= 9223372036854775807:
                raise ValueError
        except ValueError:
            raise Http404("Không tìm thấy tin học việc.")
        selected_job = get_object_or_404(jobs, pk=job_pk)
        scoped = scoped.filter(application__opportunity=selected_job)
    scoped = scoped.select_related("application__student", "application__opportunity__company", "application__opportunity__position").order_by("starts_at", "pk")
    events = list(scoped.filter(starts_at__gte=start_at, starts_at__lt=end_at)
                  .exclude(status__in=[InterviewStatus.DECLINED, InterviewStatus.CANCELLED])
                  .filter(Q(application__opportunity__company__user=request.user) | Q(status__in=ACTIVE_INTERVIEW_STATUSES, application__status="INTERVIEW"))
                  .filter(application__status__in=HIRABLE_STATUSES))
    days = []
    for index, label in enumerate(("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")):
        day = start + timedelta(days=index)
        day_start = timezone.make_aware(datetime.combine(day, time.min), tz)
        day_end = day_start + timedelta(days=1)
        days.append({"date": day, "label": label, "events": [
            item for item in events if day_start <= item.starts_at < day_end
        ]})
    upcoming = list(scoped.filter(starts_at__gte=timezone.now(), status__in=ACTIVE_INTERVIEW_STATUSES,
                             application__status__in=SCHEDULABLE_APPLICATION_STATUSES)[:20])
    eligible = set(with_hire_availability(Application.objects.filter(
        pk__in={item.application_id for item in events + upcoming}
    )).filter(can_hire=True).values_list("pk", flat=True))
    mentors_by_company = {}
    now = timezone.now()
    for item in events + upcoming:
        company = item.application.opportunity.company
        item.is_owner = company.user_id == request.user.pk
        item.staff_interviewer = item.interviewer_id in grant_ids and not item.is_owner
        item.can_decide = (
            item.staff_interviewer and item.application.status == "INTERVIEW"
            and item.status == InterviewStatus.CONFIRMED and item.starts_at <= now
        )
        item.can_hire = item.application_id in eligible
        if item.staff_interviewer:
            if company.pk not in mentors_by_company:
                mentors_by_company[company.pk] = list(available(company, CompanyStaffRole.MENTOR))
            item.mentors = mentors_by_company[company.pk]
    return render(request, "interviews/calendar.html", {
        "days": days, "week_start": start, "week_end": end - timedelta(days=1),
        "previous_week": start - timedelta(days=7), "next_week": end,
        "today": today, "jobs": jobs, "selected_job": selected_job, "upcoming": upcoming,
        "is_owner": is_owner,
    })
