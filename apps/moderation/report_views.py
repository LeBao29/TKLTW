"""MD086/087 (admin) và trang 'Báo cáo của tôi' cho người gửi (MD077/080/087)."""
import re

from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import UserRole
from apps.accounts.permissions import AdminPermissionRequiredMixin, RoleRequiredMixin

from . import report_services as svc
from .forms import ReportFilterForm, ReportReplyForm, ReportResolveForm
from .models import Report, ReportStatus
from .views import serve_private_file

CODE_RE = re.compile(r"^RPT-\d{4}-(\d+)$", re.IGNORECASE)
PENDING_STATUSES = (ReportStatus.OPEN, ReportStatus.IN_REVIEW)
PROCESSED_STATUSES = (ReportStatus.RESOLVED, ReportStatus.REJECTED)


def report_list_url(tab):
    return reverse("moderation:report-list") + "?tab=" + tab


class ReportListView(AdminPermissionRequiredMixin, ListView):
    permission_required = svc.PERM
    template_name = "moderation/report_list.html"
    context_object_name = "items"
    paginate_by = 20

    def get_tab(self):
        tab = self.request.GET.get("tab")
        if tab in ("pending", "processed"):
            return tab
        # Keep old links using only a terminal status working.
        return "processed" if self.request.GET.get("status") in PROCESSED_STATUSES else "pending"

    def get_statuses(self):
        return PROCESSED_STATUSES if self.get_tab() == "processed" else PENDING_STATUSES

    def get_filter_form(self):
        data = self.request.GET.copy()
        valid_statuses = self.get_statuses()
        if data.get("status") not in valid_statuses:
            data["status"] = ""
        form = ReportFilterForm(data)
        form.fields["status"].choices = [
            ("", "Tất cả"), *[(status.value, status.label) for status in valid_statuses]
        ]
        return form

    def get_queryset(self):
        qs = Report.objects.filter(status__in=self.get_statuses()).select_related(
            "reporter", "target_user", "target_opportunity", "assigned_to"
        )
        if self.get_tab() == "processed":
            qs = qs.order_by("-resolved_at", "-pk")
        else:
            qs = qs.order_by("-created_at", "-pk")
        form = self.get_filter_form()
        if form.is_valid():
            data = form.cleaned_data
            if q := data.get("q", "").strip():
                cond = Q(title__icontains=q) | Q(reporter__email__icontains=q)
                if match := CODE_RE.match(q):
                    cond |= Q(pk=int(match.group(1)))
                qs = qs.filter(cond)
            if data.get("status"):
                qs = qs.filter(status=data["status"])
            if data.get("kind") == "user":
                qs = qs.filter(target_user__isnull=False)
            elif data.get("kind") == "opportunity":
                qs = qs.filter(target_opportunity__isnull=False)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = self.get_filter_form()
        ctx["filter_form"] = form
        ctx["tab"] = self.get_tab()
        query = form.data.copy()
        for key in list(query):
            if key not in ("q", "status", "kind"):
                del query[key]
        query["tab"] = ctx["tab"]
        ctx["querystring"] = query.urlencode()
        # Switching queues preserves search/target filters, but not state or page.
        query.pop("status", None)
        query["tab"] = "pending"
        ctx["pending_url"] = reverse("moderation:report-list") + "?" + query.urlencode()
        query["tab"] = "processed"
        ctx["processed_url"] = reverse("moderation:report-list") + "?" + query.urlencode()
        return ctx


class ReportDetailView(AdminPermissionRequiredMixin, TemplateView):
    permission_required = svc.PERM
    template_name = "moderation/report_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        report = get_object_or_404(
            Report.objects.select_related("reporter", "target_user", "target_opportunity", "assigned_to"), pk=self.kwargs["pk"]
        )
        user = self.request.user
        ctx.update(
            report=report,
            back_url=report_list_url("processed" if report.status in PROCESSED_STATUSES else "pending"),
            replies=report.replies.select_related("author"),
            can_take=report.status == ReportStatus.OPEN,
            can_resolve=report.status == ReportStatus.IN_REVIEW and (report.assigned_to_id == user.pk or user.is_superuser),
            can_reply=report.status in (ReportStatus.RESOLVED, ReportStatus.REJECTED),
            resolve_form=kwargs.get("resolve_form") or ReportResolveForm(initial={"action": "NONE"}),
            reply_form=kwargs.get("reply_form") or ReportReplyForm(),
        )
        return ctx


class ReportActionView(AdminPermissionRequiredMixin, View):
    http_method_names = ["post"]
    permission_required = svc.PERM
    form_class = None
    success_message = "Đã ghi nhận xử lý."

    def run(self, request, pk, form):
        raise NotImplementedError

    def get_success_url(self, detail_url):
        return detail_url

    def post(self, request, pk):
        form = self.form_class(request.POST) if self.form_class else None
        url = reverse("moderation:report-detail", args=[pk])
        if form is not None and not form.is_valid():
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
            messages.success(request, self.success_message)
            return redirect(self.get_success_url(url))
        return redirect(url)


class ReportTakeView(ReportActionView):
    def run(self, request, pk, form):
        svc.take_report(actor=request.user, report_id=pk, request=request)


class ReportResolveView(ReportActionView):
    form_class = ReportResolveForm
    success_message = "Đã ghi nhận kết luận. Báo cáo đã chuyển vào mục Đã xử lý."

    def get_success_url(self, detail_url):
        return report_list_url("processed")

    def run(self, request, pk, form):
        data = form.cleaned_data
        svc.resolve_report(actor=request.user, report_id=pk, decision=data["decision"], resolution=data["resolution"],
                           action=data["action"], reply=data["reply"], request=request)


class ReportReplyView(ReportActionView):
    form_class = ReportReplyForm
    success_message = "Đã gửi phản hồi cho người báo cáo."

    def run(self, request, pk, form):
        svc.reply_to_report(actor=request.user, report_id=pk, body=form.cleaned_data["body"], request=request)


class ReportEvidenceView(AdminPermissionRequiredMixin, View):
    permission_required = svc.PERM

    def get(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        return serve_private_file(request, report.evidence, action="report_evidence_viewed", target=report)


# ------------------------------------------------------------ người gửi báo cáo (MD077, MD080, MD087)
class MyReportListView(RoleRequiredMixin, ListView):
    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)
    template_name = "moderation/my_reports.html"
    context_object_name = "reports"
    paginate_by = 20

    def get_queryset(self):
        return Report.objects.filter(reporter=self.request.user).select_related("target_user", "target_opportunity")


class MyReportDetailView(RoleRequiredMixin, TemplateView):
    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)
    template_name = "moderation/my_report_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Người gửi chỉ thấy báo cáo của mình; ghi chú nội bộ (resolution) không được đưa ra ngoài.
        report = get_object_or_404(Report, pk=self.kwargs["pk"], reporter=self.request.user)
        ctx.update(report=report, replies=report.replies.all())
        return ctx
