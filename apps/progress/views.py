
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST

from apps.accounts.models import UserRole
from apps.accounts.permissions import role_required
from apps.applications.models import (
    Application,
    ApplicationStatus,
)
from apps.companies.models import CompanyStatus

from .forms import (
    ProgressForm,
    EvaluationForm,
    CompletionForm,
)

from .services import (
    get_learning_application,
    get_progress_entries,
    get_evaluations,
    create_progress,
    create_evaluation,
    complete_learning,
)


S = ApplicationStatus


def _get_owned_learning(request, application_id):

    try:
        return get_learning_application(
            user=request.user,
            application_id=application_id,
        )

    except Application.DoesNotExist as exc:
        raise Http404(
            "Không tìm thấy đơn học việc."
        ) from exc


def _render_detail(
    request,
    application,
    progress_form=None,
    evaluation_form=None,
    completion_form=None,
):

    is_student = request.user.role == UserRole.STUDENT

    is_employer = request.user.role == UserRole.EMPLOYER

    is_in_progress = (
        application.status == S.IN_PROGRESS
    )

    can_add_progress = (
        is_student and is_in_progress
    )

    can_evaluate = (
        is_employer
        and is_in_progress
        and application.opportunity.company.status
        == CompanyStatus.VERIFIED
    )

    progress_entries = get_progress_entries(
        user=request.user,
        application_id=application.pk,
    )

    evaluations = get_evaluations(
        user=request.user,
        application_id=application.pk,
    )

    latest_progress = progress_entries.first()
    latest_percent = (
    latest_progress.progress_percent
    if latest_progress is not None
    else 0
)

    final_evaluation = evaluations.filter(
        is_final=True
    ).first()

    context = {
        "application": application,

        "layout": (
            "layouts/student.html"
            if is_student
            else "layouts/employer.html"
        ),

        "is_student": is_student,
        "is_employer": is_employer,
        "is_in_progress": is_in_progress,

        "can_add_progress": can_add_progress,
        "can_evaluate": can_evaluate,

        "progress_entries": progress_entries,
        "evaluations": evaluations,
        "latest_progress": latest_progress,
        "latest_percent": latest_percent,
        "final_evaluation": final_evaluation,

        "progress_form": (
            progress_form
            if progress_form is not None
            else ProgressForm()
        ),

        "evaluation_form": (
            evaluation_form
            if evaluation_form is not None
            else EvaluationForm(
                application=application
            )
        ),

        "completion_form": (
            completion_form
            if completion_form is not None
            else CompletionForm()
        ),
    }

    return render(
        request,
        "progress/detail.html",
        context,
    )


# ============================================================
# MD067 - VIEW LEARNING PROGRESS AND EVALUATIONS
# ============================================================

@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
def learning_detail(request, application_id):

    application = _get_owned_learning(
        request,
        application_id,
    )

    return _render_detail(
        request,
        application,
    )


# ============================================================
# MD066 - CREATE LEARNING PROGRESS
# ============================================================

@role_required(UserRole.STUDENT)
@require_POST
def progress_create(request, application_id):

    application = _get_owned_learning(
        request,
        application_id,
    )

    form = ProgressForm(request.POST)

    if form.is_valid():

        try:
            create_progress(
                actor=request.user,
                application_id=application.pk,
                report_date=form.cleaned_data["report_date"],
                content=form.cleaned_data["content"],
                progress_percent=form.cleaned_data[
                    "progress_percent"
                ],
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        except Application.DoesNotExist as exc:
            raise Http404 from exc

        else:
            messages.success(
                request,
                "Cập nhật nhật ký học việc thành công.",
            )

            return redirect(
                "progress:detail",
                application_id=application.pk,
            )

    application.refresh_from_db()

    return _render_detail(
        request,
        application,
        progress_form=form,
    )


# ============================================================
# MD073 - CREATE EMPLOYER EVALUATION
# ============================================================

@role_required(UserRole.EMPLOYER)
@require_POST
def evaluation_create(request, application_id):

    application = _get_owned_learning(
        request,
        application_id,
    )

    form = EvaluationForm(
        request.POST,
        application=application,
    )

    if form.is_valid():

        selected_progress = form.cleaned_data["progress"]

        try:
            create_evaluation(
                actor=request.user,
                application_id=application.pk,
                comment=form.cleaned_data["comment"],
                score=form.cleaned_data["score"],
                progress_id=(
                    selected_progress.pk
                    if selected_progress
                    else None
                ),
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        except Application.DoesNotExist as exc:
            raise Http404 from exc

        else:
            messages.success(
                request,
                "Gửi nhận xét học việc thành công.",
            )

            return redirect(
                "progress:detail",
                application_id=application.pk,
            )

    application.refresh_from_db()

    return _render_detail(
        request,
        application,
        evaluation_form=form,
    )


# ============================================================
# MD074 - COMPLETE LEARNING
# ============================================================

@role_required(UserRole.EMPLOYER)
@require_POST
def learning_complete(request, application_id):

    application = _get_owned_learning(
        request,
        application_id,
    )

    form = CompletionForm(request.POST)

    if form.is_valid():

        try:
            complete_learning(
                actor=request.user,
                application_id=application.pk,
                comment=form.cleaned_data["comment"],
                score=form.cleaned_data["score"],
            )

        except ValidationError as exc:
            form.add_error(None, exc.messages)

        except Application.DoesNotExist as exc:
            raise Http404 from exc

        else:
            messages.success(
                request,
                "Xác nhận hoàn thành học việc thành công.",
            )

            return redirect(
                "progress:detail",
                application_id=application.pk,
            )

    application.refresh_from_db()

    return _render_detail(
        request,
        application,
        completion_form=form,
    )
