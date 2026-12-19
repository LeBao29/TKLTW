"""Giao diện admin cho tin học việc: MD031 (theo dõi), MD083 (duyệt), MD084 (kiểm duyệt nội dung), MD085 (gỡ tin)."""
from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.accounts.admin_services import AdminActionError
from apps.accounts.permissions import AdminPermissionRequiredMixin

from . import content_rules, opportunity_services as svc
from .forms import ContentCheckForm, OpportunityFilterForm, OpportunityReviewForm, RemoveOpportunityForm
from .models import ModerationRecord, Report

ANY_OPPORTUNITY_PERM = (svc.PERM_MONITOR, svc.PERM_REVIEW, svc.PERM_MODERATE)


class OpportunityListView(AdminPermissionRequiredMixin, ListView):
    """MD031: tin toàn hệ thống theo trạng thái/khoảng thời gian; cũng là hàng chờ duyệt (?status=PENDING)."""

    permission_required = ANY_OPPORTUNITY_PERM
    template_name = "moderation/opportunity_list.html"
    context_object_name = "items"

    def get_filter_form(self):
        return OpportunityFilterForm(self.request.GET or None)

    def get_paginate_by(self, queryset):
        form = self.get_filter_form()
        return (form.cleaned_data.get("per_page") or 20) if form.is_valid() else 20

    def get_queryset(self):
        qs = svc.with_effective_status(svc.opportunity_model().objects.select_related("company__user")).order_by("-created_at", "-pk")
        form = self.get_filter_form()
        if form.is_valid():
            data = form.cleaned_data
            if q := data.get("q", "").strip():
                qs = qs.filter(Q(title__icontains=q) | Q(company__name__icontains=q))
            if data.get("status"):
                qs = qs.filter(current_status=data["status"])
            if data.get("created_from"):
                qs = qs.filter(created_at__date__gte=data["created_from"])
            if data.get("created_to"):
                qs = qs.filter(created_at__date__lte=data["created_to"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        counts = svc.status_counts()
        for opp in ctx["items"]:
            opp.is_public = svc.is_publicly_visible(opp)
            opp.status_label = svc.STATUS_LABELS.get(opp.current_status, opp.current_status)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(
            filter_form=self.get_filter_form(),
            status_cards=[(s, svc.STATUS_LABELS[s], counts[s]) for s in svc.ALL_STATUSES],
            querystring=params.urlencode(),
        )
        return ctx


class OpportunityDetailView(AdminPermissionRequiredMixin, TemplateView):
    permission_required = ANY_OPPORTUNITY_PERM
    template_name = "moderation/opportunity_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        opp = get_object_or_404(svc.opportunity_model().objects.select_related("company__user"), pk=self.kwargs["pk"])
        user = self.request.user
        current = svc.effective_status(opp)
        weekdays = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật")
        shifts = [
            {"day": weekdays[row.weekday], "start": f"{row.start_time//60:02}:{row.start_time%60:02}",
             "end": f"{row.end_time//60:02}:{row.end_time%60:02}"}
            for row in opp.workschedule_set.order_by("weekday", "start_time")
        ]
        opp.status_label = svc.STATUS_LABELS.get(current, current)
        ctx.update(
            opp=opp, shifts=shifts,
            is_public=svc.is_publicly_visible(opp),
            flags=content_rules.scan_opportunity(opp),
            problems=svc.completeness_problems(opp) if opp.status == svc.PENDING else [],
            records=ModerationRecord.objects.filter(opportunity=opp).select_related("actor"),
            related_reports=Report.objects.filter(target_opportunity=opp) if user.has_perm("moderation.handle_report") else [],
            can_review=opp.status == svc.PENDING and user.has_perm(svc.PERM_REVIEW),
            can_check=current in svc.CHECKABLE and user.has_perm(svc.PERM_MODERATE),
            can_remove=current in svc.REMOVABLE and user.has_perm(svc.PERM_MODERATE),
            review_form=kwargs.get("review_form") or OpportunityReviewForm(),
            check_form=kwargs.get("check_form") or ContentCheckForm(),
            remove_form=kwargs.get("remove_form") or RemoveOpportunityForm(),
        )
        return ctx


class OpportunityActionView(AdminPermissionRequiredMixin, View):
    """POST thao tác lên một tin; lỗi nghiệp vụ hiện ở trang chi tiết, 404 nếu không có tin."""

    http_method_names = ["post"]
    form_class = None

    def run(self, request, pk, form):
        raise NotImplementedError

    def post(self, request, pk):
        form = self.form_class(request.POST)
        url = reverse("moderation:opportunity-detail", args=[pk])
        if not form.is_valid():
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
            return redirect(url)
        try:
            self.run(request, pk, form)
        except AdminActionError as exc:
            if exc.code == "not_found":
                raise Http404 from exc
            messages.error(request, exc.message)
        else:
            messages.success(request, "Đã ghi nhận xử lý.")
        return redirect(url)


class OpportunityReviewView(OpportunityActionView):
    permission_required = svc.PERM_REVIEW
    form_class = OpportunityReviewForm

    def run(self, request, pk, form):
        svc.review_opportunity(actor=request.user, opportunity_id=pk, decision=form.cleaned_data["decision"],
                               reason=form.cleaned_data["reason"], request=request)


class ContentCheckView(OpportunityActionView):
    permission_required = svc.PERM_MODERATE
    form_class = ContentCheckForm

    def run(self, request, pk, form):
        svc.check_content(actor=request.user, opportunity_id=pk, outcome=form.cleaned_data["outcome"],
                          reason=form.cleaned_data["reason"], request=request)


class OpportunityRemoveView(OpportunityActionView):
    permission_required = svc.PERM_MODERATE
    form_class = RemoveOpportunityForm

    def run(self, request, pk, form):
        svc.remove_opportunity(actor=request.user, opportunity_id=pk, reason=form.cleaned_data["reason"], request=request)
