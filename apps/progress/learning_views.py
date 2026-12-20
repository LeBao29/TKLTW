"""Assigned mentor/student learning workspace; every mutation is scoped and atomic."""
from uuid import uuid4
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Case, Count, OuterRef, Q, Subquery, Value, When
from django.http import Http404, FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_GET
from apps.accounts.permissions import role_required
from apps.accounts.models import UserRole
from apps.applications.models import Application, ApplicationStatus
from apps.companies.staff_rbac import available
from apps.mediafiles.storage import DatabaseStorage
from apps.notifications.services import create_notification
from apps.opportunities.models import Opportunity
from .models import LearningPlan, LearningTask, TaskSubmission, WeeklyEvaluation, GuidanceSession, Progress
from .learning_forms import PlanForm, TaskForm, SubmissionForm, ReviewForm, WeekForm, GuidanceForm
from .forms import CompletionForm
from .services import complete_learning

PREFIX = "private/learning/"
S = LearningTask.Status


def access(user, application_id, *, lock=False):
    app = get_object_or_404(Application.objects.select_related("opportunity__company", "student__user", "mentor__user"), pk=application_id)
    if lock:
        Opportunity.objects.select_for_update().get(pk=app.opportunity_id)
        app = Application.objects.select_for_update().get(pk=app.pk)
    if app.status not in ("ACCEPTED", "IN_PROGRESS", "COMPLETED", "CANCELLED"):
        raise PermissionDenied
    if user.is_student and app.student.user_id == user.pk:
        return app, False
    if user.is_employer:
        grants = available(app.opportunity.company, "MENTOR").filter(pk=app.mentor_id, user=user)
        if lock:
            grants = grants.select_for_update(of=("self",))
        if grants.first() is not None:
            return app, True
        # Owners may inspect but not mutate the dedicated mentor workspace.
        if app.opportunity.company.user_id == user.pk:
            if lock:
                raise PermissionDenied
            return app, False
    raise Http404


def notify(app, mentor, title):
    recipient = app.student.user if mentor else (
        available(app.opportunity.company, "MENTOR").filter(pk=app.mentor_id).first()
    )
    if not mentor:
        recipient = recipient.user if recipient else None
    if recipient:
        create_notification(recipient=recipient, title=title, body=app.opportunity.title,
                            target_url=reverse("progress:workspace", args=[app.pk]))


def valid(form):
    if not form.is_valid():
        raise ValidationError([str(e) for errors in form.errors.values() for e in errors])
    return form.cleaned_data


def save(form, **fields):
    valid(form)
    obj = form.save(commit=False)
    for k, v in fields.items():
        setattr(obj, k, v)
    obj.full_clean()
    obj.save()
    return obj


def object_id(value):
    if not value or not value.isascii() or not value.isdigit() or len(value) > 18:
        raise Http404
    return int(value)


@transaction.atomic
def mutate(request, application_id):
    app, mentor = access(request.user, application_id, lock=True)
    action = request.POST.get("action")
    if app.status not in ("ACCEPTED", "IN_PROGRESS"):
        raise PermissionDenied
    d = request.POST
    if action in {"plan", "task", "edit", "cancel", "review", "week", "guidance", "cancel-guidance", "complete"} and not mentor:
        raise PermissionDenied
    if action in {"start-task", "submit"} and not request.user.is_student:
        raise PermissionDenied
    if action == "plan":
        save(PlanForm(d, instance=LearningPlan.objects.filter(application=app).first()), application=app)
        notify(app, mentor, "Kế hoạch học việc được cập nhật")
    elif action == "task":
        save(TaskForm(d), application=app)
        notify(app, mentor, "Bạn được giao nhiệm vụ mới")
    elif action in {"edit", "cancel", "start-task", "submit", "review"}:
        task = get_object_or_404(LearningTask, application=app, pk=object_id(d.get("task")))
        if task.status in (S.DONE, S.CANCELLED):
            raise ValidationError("Nhiệm vụ đã kết thúc.")
        if action == "edit":
            if task.status == S.SUBMITTED:
                raise ValidationError("Hãy kiểm tra bài nộp trước khi chỉnh sửa nhiệm vụ.")
            save(TaskForm(d, instance=task))
            notify(app, mentor, "Nhiệm vụ được cập nhật")
            return
        if action == "cancel":
            task.status = S.CANCELLED
        elif action == "start-task":
            if app.status != "IN_PROGRESS" or task.status not in (S.PENDING, S.REVISION):
                raise ValidationError("Chưa thể bắt đầu nhiệm vụ.")
            task.status = S.DOING
        elif action == "submit":
            if app.status != "IN_PROGRESS" or task.status not in (S.PENDING, S.DOING, S.REVISION):
                raise ValidationError("Nhiệm vụ chưa thể nộp.")
            form = SubmissionForm(d, request.FILES)
            values = valid(form)
            item = TaskSubmission(task=task, notes=values["notes"], link=values["link"])
            if values.get("validated_file"):
                name, suffix, data = values["validated_file"]
                item.file_key = DatabaseStorage().save(PREFIX+uuid4().hex+suffix, ContentFile(data))
                item.file_name = name
            item.full_clean()
            item.save()
            task.status = S.SUBMITTED
        elif action == "review":
            if task.status != S.SUBMITTED or d.get("decision") not in ("DONE", "REVISION"):
                raise ValidationError("Không có bài nộp cần kiểm tra.")
            item = get_object_or_404(task.submissions, status="SUBMITTED", pk=object_id(d.get("submission")))
            item.feedback = valid(ReviewForm(d))["feedback"]
            item.status = d["decision"]
            item.reviewer = request.user
            item.reviewed_at = timezone.now()
            item.save()
            task.status = item.status
        task.save(update_fields=["status", "updated_at"])
        notify(app, mentor, f"{task.title[:100]} · {task.get_status_display()}")
    elif action == "week":
        if app.status != "IN_PROGRESS":
            raise PermissionDenied
        form = WeekForm(d)
        values = valid(form)
        form.instance = WeeklyEvaluation.objects.filter(application=app, week=values["week"]).first() or form.instance
        # Rebind so the instance receives the cleaned field values.
        save(WeekForm(d, instance=form.instance), application=app, reviewer=request.user)
        notify(app, mentor, "Bạn có đánh giá tuần mới")
    elif action == "guidance":
        save(GuidanceForm(d), application=app)
        notify(app, mentor, "Lịch hướng dẫn mới")
    elif action == "cancel-guidance":
        session = get_object_or_404(GuidanceSession, application=app, pk=object_id(d.get("session")))
        if session.cancelled:
            raise ValidationError("Lịch đã được hủy.")
        session.cancelled = True
        session.save(update_fields=["cancelled", "updated_at"])
        notify(app, mentor, "Lịch hướng dẫn đã hủy")
    elif action == "complete":
        values = valid(CompletionForm(d))
        if app.learning_tasks.exclude(status__in=[S.DONE, S.CANCELLED]).exists():
            raise ValidationError("Cần hoàn thành hoặc hủy các nhiệm vụ đang mở trước khi kết thúc.")
        complete_learning(actor=request.user, application_id=app.pk, comment=values["comment"], score=values["score"])
    else:
        raise PermissionDenied


@never_cache
@role_required(UserRole.STUDENT)
@require_GET
def student_learning_list(request):
    """All of the student's own placements, independent of notifications."""
    status = ApplicationStatus
    latest = Progress.objects.filter(application_id=OuterRef("pk")).order_by("-report_date", "-pk")
    applications = Application.objects.filter(
        student__user=request.user,
        status__in=(status.ACCEPTED, status.IN_PROGRESS, status.COMPLETED, status.CANCELLED),
    ).select_related("opportunity__company", "opportunity__position").annotate(
        latest_percent=Subquery(latest.values("progress_percent")[:1]),
        task_count=Count("learning_tasks", filter=~Q(learning_tasks__status=S.CANCELLED)),
        done_count=Count("learning_tasks", filter=Q(learning_tasks__status=S.DONE)),
        priority=Case(
            When(status=status.IN_PROGRESS, then=Value(0)),
            When(status=status.ACCEPTED, then=Value(1)),
            default=Value(2),
        ),
    ).order_by("priority", "-updated_at", "-pk")
    return render(request, "progress/student_list.html", {"applications": applications})


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_http_methods(["GET", "POST"])
def workspace(request, application_id):
    app, mentor = access(request.user, application_id)
    if request.method == "POST":
        try:
            mutate(request, application_id)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Đã cập nhật học việc.")
        return redirect("progress:workspace", application_id=app.pk)
    plan = LearningPlan.objects.filter(application=app).first()
    tasks = list(app.learning_tasks.prefetch_related("submissions"))
    weeks = list(app.weekly_evaluations.all())
    for task in tasks:
        task.edit_form = TaskForm(instance=task, auto_id=f"task_{task.pk}_%s")
        task.submit_form = SubmissionForm(auto_id=f"submit_{task.pk}_%s")
        task.overdue = task.due_date < timezone.localdate() and task.status not in (S.DONE, S.CANCELLED)
    return render(request, "progress/workspace.html", {
        "application": app, "layout": "layouts/student.html" if request.user.is_student else "layouts/employer.html",
        "mentor": mentor, "student": request.user.is_student, "editable": app.status in ("ACCEPTED", "IN_PROGRESS"),
        "in_progress": app.status == "IN_PROGRESS", "plan": plan, "plan_form": PlanForm(instance=plan),
        "tasks": tasks, "task_form": TaskForm(auto_id="new_task_%s"), "weeks": weeks, "week_form": WeekForm(),
        "sessions": app.guidance_sessions.all(), "guidance_form": GuidanceForm(), "review_form": ReviewForm(auto_id=False),
        "completion_form": CompletionForm(), "done_count": sum(t.status == S.DONE for t in tasks),
        "overdue_count": sum(t.overdue for t in tasks),
        "average": sum(w.score for w in weeks)/len(weeks) if weeks else None,
        "journal": app.progress_set.order_by("-report_date"), "evaluations": app.evaluation_set.order_by("-created_at"),
    })


@never_cache
@role_required(UserRole.STUDENT, UserRole.EMPLOYER)
@require_GET
def learning_file(request, application_id, file_id):
    app, _ = access(request.user, application_id)
    item = get_object_or_404(TaskSubmission, task__application=app, pk=file_id)
    if not item.file_key.startswith(PREFIX):
        raise Http404
    try:
        file = DatabaseStorage().open(item.file_key)
    except OSError as exc:
        raise Http404 from exc
    response = FileResponse(file, as_attachment=True, filename=item.file_name, content_type="application/octet-stream")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
