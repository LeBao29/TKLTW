
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.views import get_owned_application
from apps.companies.models import CompanyStatus

from .forms import InterviewScheduleForm, InterviewStatusForm
from .models import Interview
from .services import (
    ACTIVE_INTERVIEW_STATUSES,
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

    can_schedule = (
        not is_student
        and application.status in SCHEDULABLE_APPLICATION_STATUSES
        and application.opportunity.company.status == CompanyStatus.VERIFIED
        and not interviews.filter(
            status__in=ACTIVE_INTERVIEW_STATUSES,
        ).exists()
    )

    return render(
        request,
        "interviews/list.html",
        {
            "application": application,
            "interviews": interviews,
            "is_student": is_student,
            "can_schedule": can_schedule,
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

    form = InterviewScheduleForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        try:
            schedule_interview(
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

            return redirect(
                "interviews:list",
                application_id=application.pk,
            )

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
