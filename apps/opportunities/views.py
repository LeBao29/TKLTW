"""Employer opportunity workspace; all writes are owner-scoped and transactional."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone
from apps.accounts.audit import log_event
from .capacity import with_reserved_count
from .lifecycle import effective_status, with_effective_status, RENEWABLE

from apps.accounts.permissions import role_required
from apps.companies.services import get_or_create_company_profile
from apps.moderation.models import AuditLog, ModerationRecord
from apps.moderation.opportunity_services import completeness_problems
from apps.schedules.models import WorkSchedule
from .forms import OpportunityForm, RequirementForm, RenewalForm
from .models import Opportunity, OpportunityRequirement, OpportunityStatus as S
from .submission_service import publish_opportunity
from .composer import composer, validate_rows, replace_rows, sync_hours, duration

def owned(request, pk, lock=False):
    qs = Opportunity.objects.filter(company__user=request.user)
    if lock:
        qs = qs.select_for_update()
    return get_object_or_404(qs, pk=pk)

@role_required("EMPLOYER")
@require_http_methods(["GET"])
def listing(request):
    jobs = with_reserved_count(with_effective_status(Opportunity.objects.filter(company__user=request.user))).select_related("position").order_by("-created_at", "-pk")
    status = request.GET.get("status", "")
    if status not in S.values:
        status = ""
    if status:
        jobs = jobs.filter(current_status=status)
    for job in jobs:
        job.status_label = S(job.current_status).label
    return render(request, "opportunities/employer_list.html", {
        "jobs": jobs, "selected_status": status, "status_choices": S.choices,
    })

def compose_response(request, instance, *, job=None):
    form = OpportunityForm(request.POST if request.method == "POST" else None, instance=instance)
    skills, shifts = composer(instance, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid() and validate_rows(form, skills, shifts):
        try:
            with transaction.atomic():
                saved = form.save()
                replace_rows(saved, skills, shifts)
                if request.POST.get("action") == "publish":
                    publish_opportunity(actor=request.user, opportunity_id=saved.pk)
        except ValidationError as exc:
            form.add_error(None, exc.messages)
        else:
            messages.success(request, "Đã đăng tin học việc." if request.POST.get("action") == "publish" else "Đã lưu bản nháp.")
            return redirect("opportunities:detail", pk=saved.pk)
    return render(request,"opportunities/employer_form.html", {"form":form,"job":job,"skills":skills,"shifts":shifts})


@role_required("EMPLOYER")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def create(request):
    company = get_or_create_company_profile(request.user)
    return compose_response(request, Opportunity(company=company))


@role_required("EMPLOYER")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit(request, pk):
    job = owned(request, pk, lock=request.method == "POST")
    if job.status not in (S.DRAFT,S.REJECTED,S.PENDING):
        messages.error(request,"Chỉ được sửa tin nháp, tin bị từ chối hoặc tin chờ đăng cũ.")
        return redirect("opportunities:detail", pk=pk)
    job.status = S.DRAFT
    return compose_response(request,job,job=job)

def can_delete_draft(job):
    return (job.status == S.DRAFT and not job.published_at
            and not ModerationRecord.objects.filter(opportunity=job).exists()
            and not AuditLog.objects.filter(target_type=job._meta.label, target_id=job.pk,
                                            action__in=["opportunity_revision_started", "opportunity_renewed"]).exists())


def detail_response(request, job, form=None, renewal_form=None):
    current = effective_status(job)
    job.reserved_count = with_reserved_count(Opportunity.objects.filter(pk=job.pk)).values_list("reserved_count", flat=True).get()
    weekly, total = duration(list(job.workschedule_set.values("weekday","start_time","end_time")), job.start_date, job.end_date)
    return render(request, "opportunities/employer_detail.html", {
        "weekly_duration":f"{weekly//60} giờ {weekly%60} phút", "period_duration":f"{total//60} giờ {total%60} phút",
        "job": job, "editable": current in (S.DRAFT,S.PENDING),
        "current_status": current, "status_label": S(current).label,
        "can_renew": current in RENEWABLE,
        "renewal_form": renewal_form if renewal_form is not None else RenewalForm(job=job),
        "can_delete": can_delete_draft(job),
        "requirements": OpportunityRequirement.objects.filter(opportunity=job).select_related("skill").order_by("skill__name"),
        "requirement_form": form if form is not None else RequirementForm(),
        "shift_count": WorkSchedule.objects.filter(opportunity=job).count(),
        "problems": completeness_problems(job) if job.status in (S.DRAFT,S.PENDING) else [],
        "review": ModerationRecord.objects.filter(opportunity=job, kind="REVIEW").order_by("-created_at", "-pk").first(),
    })

@role_required("EMPLOYER")
@require_http_methods(["GET"])
def detail(request, pk):
    return detail_response(request, owned(request, pk))

@role_required("EMPLOYER")
@require_POST
@transaction.atomic
def requirement(request, pk):
    job = owned(request, pk, lock=True)
    if job.status != S.DRAFT:
        messages.error(request, "Chỉ được thay đổi kỹ năng của tin nháp.")
        return redirect("opportunities:detail", pk=pk)
    if request.POST.get("remove"):
        get_object_or_404(OpportunityRequirement, opportunity=job, pk=request.POST["remove"]).delete()
    else:
        form = RequirementForm(request.POST)
        if not form.is_valid():
            return detail_response(request, job, form)
        OpportunityRequirement.objects.update_or_create(opportunity=job, skill=form.cleaned_data["skill"],
            defaults={"min_level": form.cleaned_data["min_level"], "required": form.cleaned_data["required"]})
    return redirect("opportunities:detail", pk=pk)

@role_required("EMPLOYER")
@require_POST
@transaction.atomic
def action(request, pk):
    job = owned(request, pk, lock=True)
    command = request.POST.get("action")
    current = effective_status(job)
    try:
        if command == "delete":
            if not can_delete_draft(job):
                raise ValidationError("Chỉ được xóa tin nháp chưa có lịch sử kiểm duyệt.")
            job.delete()
            messages.success(request, "Đã xóa tin nháp.")
            return redirect("opportunities:list")
        if command == "renew":
            if current not in RENEWABLE:
                raise ValidationError("Chỉ được gia hạn tin đang đăng, tạm dừng hoặc hết hạn.")
            form = RenewalForm(request.POST, job=job)
            if not form.is_valid():
                return detail_response(request, job, renewal_form=form)
            previous = (job.deadline, job.end_date, job.hours_per_week)
            job.deadline = form.cleaned_data["deadline"]
            job.end_date = form.cleaned_data["end_date"]
            sync_hours(job, persist=False)
            problems = completeness_problems(job)
            if problems:
                job.deadline, job.end_date, job.hours_per_week = previous
                form.add_error(None, " ".join(problems))
                return detail_response(request, job, renewal_form=form)
            job.status = S.PUBLISHED
            job.published_at = job.published_at or timezone.now()
            job.full_clean()
            job.save(update_fields=["deadline", "end_date", "status", "hours_per_week", "published_at", "updated_at"])
            log_event("opportunity_renewed", actor=request.user, target=job, request=request,
                      old_deadline=str(previous[0]), new_deadline=str(job.deadline),
                      old_end_date=str(previous[1]), new_end_date=str(job.end_date), previous_status=str(current))
            messages.success(request, "Đã gia hạn và công khai tin.")
            return redirect("opportunities:detail", pk=pk)
        if command == "revise":
            if current not in RENEWABLE:
                raise ValidationError("Tin không thể chỉnh sửa lại ở trạng thái hiện tại.")
            job.status = S.DRAFT
            job.save(update_fields=["status", "updated_at"])
            log_event("opportunity_revision_started", actor=request.user, target=job, request=request, previous_status=str(current))
            messages.success(request, "Tin đã được ẩn. Chỉnh sửa thông tin và lịch rồi đăng lại.")
            return redirect("opportunities:detail", pk=pk)
        if command == "submit":
            publish_opportunity(actor=request.user, opportunity_id=pk)
        else:
            transitions = {"pause": (S.PUBLISHED, S.PAUSED), "resume": (S.PAUSED, S.PUBLISHED)}
            if command == "close" and current in (S.PUBLISHED, S.PAUSED):
                target = S.CLOSED
            elif command in transitions and current == transitions[command][0]:
                target = transitions[command][1]
            else:
                raise ValidationError("Thao tác không hợp lệ với trạng thái hiện tại.")
            if target == S.PUBLISHED:
                sync_hours(job, persist=False)
                problems = completeness_problems(job)
                if problems:
                    raise ValidationError(problems)
            job.status = target
            job.full_clean()
            job.save(update_fields=["status", "hours_per_week", "updated_at"])
        messages.success(request, "Đã cập nhật trạng thái tin học việc.")
    except ProtectedError:
        messages.error(request, "Không thể xóa tin đã có dữ liệu liên quan.")
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect("opportunities:detail", pk=pk)
