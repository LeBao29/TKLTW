import mimetypes
import os

from django.contrib import messages
from django.db.models import F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import FormView, ListView, TemplateView, View

from apps.accounts.admin_services import AdminActionError
from apps.accounts.audit import log_event
from apps.accounts.models import User, UserRole
from apps.accounts.permissions import AdminPermissionRequiredMixin, RoleRequiredMixin

from . import services
from .forms import ReportForm, ReviewDecisionForm, ReviewFilterForm
from .models import Report
from .validators import CONTENT_TYPES, extension_of


# ------------------------------------------------------------------ dùng chung cho hàng chờ duyệt
class ReviewListView(AdminPermissionRequiredMixin, ListView):
    paginate_by = 20
    context_object_name = "items"
    search_fields: tuple = ()

    def get_filter_form(self):
        return ReviewFilterForm(self.request.GET or None)

    def get_base_queryset(self):
        raise NotImplementedError

    def get_queryset(self):
        qs = self.get_base_queryset()
        form = self.get_filter_form()
        status = "PENDING"
        if form.is_bound:
            form.is_valid()
            status = form.cleaned_data.get("status") or "PENDING"
            if q := form.cleaned_data.get("q", "").strip():
                cond = Q()
                for f in self.search_fields:
                    cond |= Q(**{f"{f}__icontains": q})
                qs = qs.filter(cond)
        self.selected_status = status
        if status != "ALL":
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.get_filter_form()
        ctx["selected_status"] = self.selected_status
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class ReviewDetailView(AdminPermissionRequiredMixin, TemplateView):
    """GET: chi tiết + form quyết định. POST: ghi quyết định rồi quay lại danh sách."""

    success_url_name = ""

    def get_object(self):
        raise NotImplementedError

    def decide(self, form):
        raise NotImplementedError

    def get_extra_context(self, obj):
        return {}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        obj = self.get_object()
        ctx.update(object=obj, form=kwargs.get("form") or ReviewDecisionForm(), **self.get_extra_context(obj))
        return ctx

    def post(self, request, *args, **kwargs):
        form = ReviewDecisionForm(request.POST)
        if form.is_valid():
            try:
                self.decide(form)
            except AdminActionError as exc:
                if exc.code == "not_found":
                    raise Http404 from exc
                form.add_error(None, exc.message)
            else:
                messages.success(request, "Đã ghi nhận quyết định.")
                return redirect(self.success_url_name)
        return self.render_to_response(self.get_context_data(form=form))


def serve_private_file(request, filefield, *, action, target):
    """Trả tệp riêng tư (giấy phép/minh chứng) cho admin có quyền; ghi nhật ký truy cập."""
    try:
        if not filefield or not filefield.storage.exists(filefield.name):
            raise Http404
    except FileNotFoundError as exc:
        raise Http404 from exc
    log_event(action, actor=request.user, target=target, request=request)
    ext = extension_of(filefield.name)
    inline = ext in CONTENT_TYPES
    try:
        file_handle = filefield.open("rb")
    except FileNotFoundError as exc:
        raise Http404 from exc
    response = FileResponse(
        file_handle,
        as_attachment=not inline,
        filename=os.path.basename(filefield.name),
        content_type=CONTENT_TYPES.get(ext) or mimetypes.guess_type(filefield.name)[0] or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


# ----------------------------------------------------------------------- MD076
class CertificateListView(ReviewListView):
    permission_required = "moderation.verify_certificate"
    template_name = "moderation/certificate_list.html"
    search_fields = ("name", "issuer", "serial", "student__full_name")

    def get_base_queryset(self):
        return services.get_model("students", "Certificate").objects.select_related("student", "reviewed_by").order_by("created_at", "pk")

    def get_queryset(self):
        qs = super().get_queryset()
        if self.selected_status in (services.VERIFIED, services.REJECTED):
            return qs.order_by(F("reviewed_at").desc(nulls_last=True), "-pk")
        return qs


class CertificateDetailView(ReviewDetailView):
    permission_required = "moderation.verify_certificate"
    template_name = "moderation/certificate_detail.html"
    success_url_name = "moderation:certificate-list"

    def get_object(self):
        qs = services.get_model("students", "Certificate").objects.select_related("student", "reviewed_by")
        return get_object_or_404(qs, pk=self.kwargs["pk"])

    def get_extra_context(self, obj):
        return {"evidence_available": bool(obj.evidence and obj.evidence.storage.exists(obj.evidence.name))}

    def decide(self, form):
        services.review_certificate(
            actor=self.request.user, certificate_id=self.kwargs["pk"], decision=form.cleaned_data["decision"],
            note=form.cleaned_data["note"], request=self.request,
        )


class CertificateEvidenceView(AdminPermissionRequiredMixin, View):
    permission_required = "moderation.verify_certificate"

    def get(self, request, pk):
        cert = get_object_or_404(services.get_model("students", "Certificate"), pk=pk)
        try:
            return serve_private_file(request, cert.evidence, action="certificate_evidence_viewed", target=cert)
        except (Http404, FileNotFoundError):
            messages.warning(request, "Không tìm thấy tệp minh chứng trong bộ lưu trữ. Yêu cầu sinh viên tải lại tệp trước khi xác minh.")
            return redirect("moderation:certificate-detail", pk=cert.pk)


# ----------------------------------------------------------------------- MD078
class CompanyListView(ReviewListView):
    permission_required = "moderation.verify_company"
    template_name = "moderation/company_list.html"
    search_fields = ("name", "tax_code", "contact_name")

    def get_base_queryset(self):
        return services.get_model("companies", "CompanyProfile").objects.select_related("user").order_by("created_at", "pk")


class CompanyDetailView(ReviewDetailView):
    permission_required = "moderation.verify_company"
    template_name = "moderation/company_detail.html"
    success_url_name = "moderation:company-list"

    def get_object(self):
        qs = services.get_model("companies", "CompanyProfile").objects.select_related("user")
        return get_object_or_404(qs, pk=self.kwargs["pk"])

    def get_extra_context(self, obj):
        documents = services.get_model("companies", "LegalDocument").objects.filter(company=obj).order_by("-created_at", "-pk")
        return {"documents": documents}

    def decide(self, form):
        services.review_company(
            actor=self.request.user, company_id=self.kwargs["pk"], decision=form.cleaned_data["decision"],
            note=form.cleaned_data["note"], request=self.request,
        )


class LegalDocumentFileView(AdminPermissionRequiredMixin, View):
    permission_required = "moderation.verify_company"

    def get(self, request, pk):
        doc = get_object_or_404(services.get_model("companies", "LegalDocument"), pk=pk)
        return serve_private_file(request, doc.file, action="legal_document_viewed", target=doc)


# ----------------------------------------------------------------------- MD077
class BaseReportView(RoleRequiredMixin, FormView):
    """Sinh viên và doanh nghiệp gửi báo cáo (MD077, MD080)."""

    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)  # MD077 (sinh viên), MD080 (doanh nghiệp)
    template_name = "moderation/report_form.html"
    form_class = ReportForm

    def get_target(self):
        raise NotImplementedError

    def target_kwargs(self, target):
        raise NotImplementedError

    def target_label(self, target):
        raise NotImplementedError

    def dispatch(self, request, *args, **kwargs):
        self.target = None
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["target_label"] = self.target_label(self.get_target())
        return ctx

    def form_valid(self, form):
        try:
            report = services.submit_report(
                reporter=self.request.user,
                reason_type=form.cleaned_data["reason_type"],
                description=form.cleaned_data["description"],
                evidence=form.cleaned_data.get("evidence"),
                request=self.request,
                **self.target_kwargs(self.get_target()),
            )
        except AdminActionError as exc:
            form.add_error(None, exc.message)
            return self.form_invalid(form)
        return redirect("moderation:report-done", pk=report.pk)


class ReportUserView(BaseReportView):
    def get_target(self):
        if self.target is None:
            target = get_object_or_404(User, pk=self.kwargs["user_id"])
            # Sinh viên báo cáo doanh nghiệp, doanh nghiệp báo cáo sinh viên; vai trò khác -> 404 (không lộ tồn tại).
            if target.role not in services.REPORTABLE_ROLES[self.request.user.role]:
                raise Http404
            self.target = target
        return self.target

    def target_kwargs(self, target):
        return {"target_user": target}

    def target_label(self, target):
        return services.display_name(target)


class ReportOpportunityView(BaseReportView):
    allowed_roles = (UserRole.STUDENT,)  # chỉ sinh viên báo cáo tin

    def get_target(self):
        if self.target is None:
            qs = services.get_model("opportunities", "Opportunity").objects.exclude(status__in=["DRAFT", "PENDING", "REJECTED"])
            self.target = get_object_or_404(qs, pk=self.kwargs["opportunity_id"])
        return self.target

    def target_kwargs(self, target):
        return {"target_opportunity": target}

    def target_label(self, target):
        return getattr(target, "title", f"Tin #{target.pk}")


class ReportDoneView(RoleRequiredMixin, TemplateView):
    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)
    template_name = "moderation/report_done.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Chỉ người gửi mới xem được mã báo cáo của mình.
        ctx["report"] = get_object_or_404(Report, pk=self.kwargs["pk"], reporter=self.request.user)
        return ctx
