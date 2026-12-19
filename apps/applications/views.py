
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.urls import reverse
from urllib.parse import urlencode
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.students.models import StudentProfile
from apps.matching.services import match
from apps.interviews.services import can_schedule_interview, with_interview_availability
from apps.opportunities.models import Opportunity
from apps.moderation.opportunity_services import public_queryset


from .forms import (
    ApplicationSubmitForm,
    ApplicationStatusForm,
    ApplicationWithdrawForm,
)
from .models import Application, ApplicationStatus
from .services import (
    EMPLOYER_TRANSITIONS,
    can_hire_application,
    with_hire_availability,
    WITHDRAWABLE_STATUSES,
    submit_application,
    withdraw_application,
    accept_application_offer,
    change_application_status,
    get_student_applications,
    get_employer_applications,
    get_accessible_application,
)


S = ApplicationStatus


def get_owned_application(request, pk):
    try:
        return get_accessible_application(
            user=request.user,
            application_id=pk,
        )
    except Application.DoesNotExist as exc:
        raise Http404("Không tìm thấy đơn ứng tuyển.") from exc


@role_required(UserRole.STUDENT)
def student_application_list(request):
    applications = get_student_applications(
        user=request.user
    )

    return render(
        request,
        "applications/student_list.html",
        {"applications": applications},
    )


@role_required(UserRole.STUDENT)
def application_submit(request, opportunity_id):
    student = get_object_or_404(
        StudentProfile,
        user=request.user,
    )

    opportunity = get_object_or_404(
        public_queryset(),
        pk=opportunity_id,
    )

    match_result = match(student, opportunity)
    is_reapplication = Application.objects.filter(student=student, opportunity=opportunity, status=S.WITHDRAWN).exists()

    form = ApplicationSubmitForm(
        request.POST if request.method == "POST" else None,
        student=student,
    )

    if request.method == "POST" and form.is_valid():
        cv = form.cleaned_data["cv"]

        try:
            application = submit_application(
                actor=request.user,
                opportunity_id=opportunity.pk,
                cv_id=cv.pk if cv else None,
                cover_note=form.cleaned_data["cover_note"],
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        else:
            messages.success(
                request,
                "Gửi yêu cầu học việc thành công.",
            )

            return redirect(
                "applications:detail",
                pk=application.pk,
            )

    return render(
        request,
        "applications/submit.html",
        {
            "form": form,
            "opportunity": opportunity,
            "match_result": match_result,
            "is_reapplication": is_reapplication,
        },
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
def application_detail(request, pk):
    application = get_owned_application(request, pk)

    is_student = request.user.role == UserRole.STUDENT

    allowed_statuses = (
        set()
        if is_student
        else EMPLOYER_TRANSITIONS.get(
            application.status,
            set(),
        )
    )

    can_hire = not is_student and can_hire_application(application)
    if not can_hire:
        allowed_statuses = allowed_statuses - {S.ACCEPTED}

    replacement_application_id = None
    can_reapply = False
    if is_student and application.status == S.WITHDRAWN:
        replacement_application_id = Application.objects.filter(
            student=application.student, opportunity=application.opportunity,
        ).exclude(status=S.WITHDRAWN).values_list("pk", flat=True).first()
        can_reapply = (
            replacement_application_id is None
            and public_queryset().filter(pk=application.opportunity_id).exists()
        )

    context = {
        "can_reapply": can_reapply,
        "can_hire": can_hire,
        "can_start": not is_student and application.status == S.ACCEPTED,
        "can_schedule_interview": not is_student and can_schedule_interview(application),
        "replacement_application_id": replacement_application_id,
        "application": application,
        "histories": application.applicationhistory_set.select_related(
            "actor"
        ).order_by("created_at", "pk"),
        "is_student": is_student,
        "layout": (
            "layouts/student.html"
            if is_student
            else "layouts/employer.html"
        ),
        "can_withdraw": (
            is_student
            and application.status in WITHDRAWABLE_STATUSES
        ),
        "can_accept": (
            is_student
            and application.status == S.OFFERED
        ),
        "can_update": bool(allowed_statuses),
        "can_reject": S.REJECTED in allowed_statuses,
        "withdraw_form": ApplicationWithdrawForm(),
        "status_form": ApplicationStatusForm(
            allowed_statuses=allowed_statuses
        ),
    }

    return render(
        request,
        "applications/detail.html",
        context,
    )


@role_required(UserRole.STUDENT)
@require_POST
def application_withdraw(request, pk):
    application = get_owned_application(request, pk)

    form = ApplicationWithdrawForm(request.POST)

    if form.is_valid():
        try:
            withdraw_application(
                application_id=application.pk,
                actor=request.user,
                reason=form.cleaned_data["reason"],
            )

        except ValidationError as exc:
            messages.error(
                request,
                " ".join(exc.messages),
            )

        else:
            messages.success(
                request,
                "Đã rút yêu cầu học việc.",
            )
    else:
        messages.error(
            request,
            "Lý do rút đơn không hợp lệ.",
        )

    return redirect(
        "applications:detail",
        pk=application.pk,
    )


@role_required(UserRole.STUDENT)
@require_POST
def application_accept(request, pk):
    application = get_owned_application(request, pk)

    try:
        accept_application_offer(
            application_id=application.pk,
            actor=request.user,
        )

    except ValidationError as exc:
        messages.error(
            request,
            " ".join(exc.messages),
        )

    else:
        messages.success(
            request,
            "Đã chấp nhận đề nghị học việc.",
        )

    return redirect(
        "applications:detail",
        pk=application.pk,
    )


@role_required(UserRole.EMPLOYER)
def employer_application_list(request):
    applications = get_employer_applications(
        user=request.user
    )

    jobs = Opportunity.objects.filter(company__user=request.user).order_by("title", "pk")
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
        applications = applications.filter(opportunity=selected_job)
    applications = with_hire_availability(with_interview_availability(applications))

    status = request.GET.get("status", "")

    if status in S.values:
        applications = applications.filter(
            status=status
        )

    return render(
        request,
        "applications/employer_list.html",
        {
            "applications": applications,
            "status_choices": S.choices,
            "selected_status": status,
            "jobs": jobs,
            "selected_job": selected_job,
        },
    )


@role_required(UserRole.EMPLOYER)
@require_POST
def application_update_status(request, pk):
    application = get_owned_application(request, pk)

    form = ApplicationStatusForm(
        request.POST,
        allowed_statuses=EMPLOYER_TRANSITIONS.get(
            application.status,
            set(),
        ),
    )

    if form.is_valid():
        try:
            change_application_status(
                application_id=application.pk,
                actor=request.user,
                new_status=form.cleaned_data["new_status"],
                reason=form.cleaned_data["reason"],
            )

        except ValidationError as exc:
            messages.error(
                request,
                " ".join(exc.messages),
            )

        else:
            messages.success(
                request,
                "Đã nhận sinh viên vào học việc." if form.cleaned_data["new_status"] == S.ACCEPTED
                else "Cập nhật trạng thái thành công.",
            )
            if request.POST.get("return_to") == "calendar":
                query = urlencode({"week": request.POST.get("week", ""), "job": application.opportunity_id})
                return redirect(f"{reverse('interviews:employer-calendar')}?{query}")
    else:
        messages.error(
            request,
            "Trạng thái hoặc dữ liệu không hợp lệ.",
        )

    return redirect(
        "applications:detail",
        pk=application.pk,
    )


@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
def application_download_cv(request, pk):
    if request.user.is_employer:
        from apps.companies.workflow import memberships, queue
        application = Application.objects.filter(pk=pk, opportunity__company__user=request.user).first()
        if not application:
            for grant in memberships(request.user).exclude(role="MENTOR"):
                application = queue(grant.company, grant.role, grant).filter(pk=pk).first()
                if application:
                    break
        if not application:
            raise Http404
    else:
        application = get_owned_application(request, pk)

    if not application.cv_file_snapshot:
        raise Http404("Đơn không có CV đính kèm.")

    try:
        file_obj = application.cv_file_snapshot.open("rb")
    except OSError as exc:
        raise Http404("Không tìm thấy tệp CV.") from exc

    response = FileResponse(
        file_obj,
        as_attachment=True,
        filename=f"application-{application.pk}-cv.pdf",
        content_type="application/pdf",
    )

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response
