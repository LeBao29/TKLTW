"""Employer opportunity workspace; all writes are owner-scoped and transactional."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone

from apps.accounts.permissions import role_required
from apps.companies.services import get_or_create_company_profile
from apps.moderation.models import ModerationRecord
from apps.moderation.opportunity_services import completeness_problems
from apps.schedules.models import WorkSchedule
from .forms import OpportunityForm, RequirementForm
from .models import Opportunity, OpportunityRequirement, OpportunityStatus as S
from .submission_service import submit_opportunity_for_review

def owned(request, pk, lock=False):
    qs = Opportunity.objects.filter(company__user=request.user)
    if lock:
        qs = qs.select_for_update()
    return get_object_or_404(qs, pk=pk)

@role_required("EMPLOYER")
@require_http_methods(["GET"])
def listing(request):
    jobs = Opportunity.objects.filter(company__user=request.user).select_related("position").order_by("-created_at", "-pk")
    return render(request, "opportunities/employer_list.html", {"jobs": jobs})

@role_required("EMPLOYER")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def create(request):
    company = get_or_create_company_profile(request.user)
    form = OpportunityForm(request.POST if request.method == "POST" else None, instance=Opportunity(company=company))
    if request.method == "POST" and form.is_valid():
        job = form.save()
        messages.success(request, "Đã lưu bản nháp. Hãy bổ sung kỹ năng và lịch tiếp nhận.")
        return redirect("opportunities:detail", pk=job.pk)
    return render(request, "opportunities/employer_form.html", {"form": form})

@role_required("EMPLOYER")
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit(request, pk):
    job = owned(request, pk, lock=request.method == "POST")
    if job.status not in (S.DRAFT, S.REJECTED):
        messages.error(request, "Chỉ được sửa tin nháp hoặc tin bị từ chối.")
        return redirect("opportunities:detail", pk=pk)
    job.status = S.DRAFT
    form = OpportunityForm(request.POST if request.method == "POST" else None, instance=job)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu bản nháp.")
        return redirect("opportunities:detail", pk=pk)
    return render(request, "opportunities/employer_form.html", {"form": form, "job": job})

def detail_response(request, job, form=None):
    return render(request, "opportunities/employer_detail.html", {
        "job": job, "editable": job.status == S.DRAFT,
        "requirements": OpportunityRequirement.objects.filter(opportunity=job).select_related("skill").order_by("skill__name"),
        "requirement_form": form if form is not None else RequirementForm(),
        "shift_count": WorkSchedule.objects.filter(opportunity=job).count(),
        "problems": completeness_problems(job) if job.status == S.DRAFT else [],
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
    try:
        if command == "delete":
            if job.status != S.DRAFT:
                raise ValidationError("Chỉ được xóa tin nháp.")
            job.delete()
            messages.success(request, "Đã xóa tin nháp.")
            return redirect("opportunities:list")
        if command == "submit":
            submit_opportunity_for_review(actor=request.user, opportunity_id=pk)
        else:
            transitions = {"pause": (S.PUBLISHED, S.PAUSED), "resume": (S.PAUSED, S.PUBLISHED)}
            if command == "close" and job.status in (S.PUBLISHED, S.PAUSED):
                target = S.CLOSED
            elif command in transitions and job.status == transitions[command][0]:
                target = transitions[command][1]
            else:
                raise ValidationError("Thao tác không hợp lệ với trạng thái hiện tại.")
            if target == S.PUBLISHED:
                problems = completeness_problems(job)
                if problems:
                    raise ValidationError(problems)
            job.status = target
            job.full_clean()
            job.save(update_fields=["status", "updated_at"])
        messages.success(request, "Đã cập nhật trạng thái tin học việc.")
    except ProtectedError:
        messages.error(request, "Không thể xóa tin đã có dữ liệu liên quan.")
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect("opportunities:detail", pk=pk)
