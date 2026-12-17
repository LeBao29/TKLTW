"""Views quản lý hồ sơ doanh nghiệp (MD016-018) và trang công khai (MD059)."""
import os

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, FormView, ListView, TemplateView, UpdateView

from apps.accounts.models import UserRole
from apps.accounts.permissions import RoleRequiredMixin

from .forms import CompanyContactForm, CompanyProfileForm, LegalDocumentSubmitForm
from .models import CompanyProfile, LegalDocument
from .services import (
    get_or_create_company_profile,
    get_public_companies_queryset,
    submit_legal_document,
)


class EmployerOnlyMixin(RoleRequiredMixin):
    allowed_roles = (UserRole.EMPLOYER,)

    def get_company_profile(self) -> CompanyProfile:
        return get_or_create_company_profile(self.request.user)


class CompanyDashboardView(EmployerOnlyMixin, TemplateView):
    template_name = "companies/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        company = self.get_company_profile()
        ctx["company"] = company
        ctx["latest_legal"] = company.legaldocument_set.order_by("-created_at", "-pk").first()
        ctx["legal_count"] = company.legaldocument_set.count()
        from apps.opportunities.models import Opportunity
        from apps.applications.models import Application, ApplicationStatus
        from apps.moderation.opportunity_services import public_queryset
        opportunities = Opportunity.objects.filter(company=company)
        applications = Application.objects.filter(opportunity__company=company)
        ctx["published_count"] = public_queryset(opportunities).count()
        ctx["applications_count"] = applications.count()
        ctx["interview_count"] = applications.filter(status=ApplicationStatus.INTERVIEW).count()
        ctx["in_progress_count"] = applications.filter(status=ApplicationStatus.IN_PROGRESS).count()
        ctx["recent_applications"] = list(applications.select_related("student", "opportunity").order_by("-submitted_at", "-pk")[:5])
        return ctx


class CompanyProfileUpdateView(EmployerOnlyMixin, UpdateView):
    """MD017: Cập nhật thông tin doanh nghiệp (logo, mô tả, lĩnh vực, địa chỉ)."""

    form_class = CompanyProfileForm
    template_name = "companies/form.html"
    success_url = reverse_lazy("companies:dashboard")

    def get_object(self, queryset=None):
        return self.get_company_profile()

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật thông tin doanh nghiệp.")
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Hồ sơ doanh nghiệp"
        ctx["page_subtitle"] = "Cập nhật tên, logo, lĩnh vực, địa chỉ và mô tả doanh nghiệp (MD017)."
        ctx["submit_label"] = "Lưu thông tin"
        ctx["is_multipart"] = True
        return ctx


class CompanyContactUpdateView(EmployerOnlyMixin, UpdateView):
    """MD018: Cập nhật thông tin người liên hệ."""

    form_class = CompanyContactForm
    template_name = "companies/form.html"
    success_url = reverse_lazy("companies:dashboard")

    def get_object(self, queryset=None):
        return self.get_company_profile()

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, "Đã cập nhật thông tin người liên hệ.")
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = "Thông tin người liên hệ"
        ctx["page_subtitle"] = "Cập nhật người phụ trách tiếp nhận và trao đổi với sinh viên (MD018)."
        ctx["submit_label"] = "Lưu người liên hệ"
        ctx["is_multipart"] = False
        return ctx


class LegalDocumentView(EmployerOnlyMixin, FormView):
    """MD016: Khai báo thông tin pháp lý (MST, giấy phép kinh doanh)."""

    form_class = LegalDocumentSubmitForm
    template_name = "companies/legal.html"
    success_url = reverse_lazy("companies:legal-document")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["company"] = self.get_company_profile()
        return kwargs

    def form_valid(self, form):
        company = self.get_company_profile()
        try:
            submit_legal_document(
                company=company,
                tax_code=form.cleaned_data["tax_code"],
                license_no=form.cleaned_data["license_no"],
                issue_date=form.cleaned_data.get("issue_date"),
                file_obj=form.cleaned_data["file"],
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
            return self.form_invalid(form)
        messages.success(
            self.request,
            "Đã nộp hồ sơ pháp lý thành công. Trạng thái doanh nghiệp đã chuyển sang Chờ xác minh.",
        )
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        company = self.get_company_profile()
        ctx["company"] = company
        ctx["documents"] = company.legaldocument_set.all()
        return ctx


class LegalDocumentDownloadView(EmployerOnlyMixin, View):
    """Chỉ chủ sở hữu doanh nghiệp mới được tải bản giấy phép đã nộp của chính mình."""

    def get(self, request, pk):
        company = self.get_company_profile()
        doc = get_object_or_404(LegalDocument, pk=pk, company=company)
        try:
            if not doc.file:
                raise FileNotFoundError
            handle = doc.file.open("rb")
        except FileNotFoundError as exc:
            raise Http404("Tệp giấy phép không tồn tại.") from exc
        response = FileResponse(handle, as_attachment=True, filename=os.path.basename(doc.file.name))
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


# --- MD059: Xem thông tin doanh nghiệp công khai ---
class PublicCompanyListView(ListView):
    template_name = "companies/public_list.html"
    context_object_name = "companies"
    paginate_by = 12

    def get_queryset(self):
        qs = get_public_companies_queryset()
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(field__icontains=q) | Q(address__icontains=q)
            )
        return qs.order_by("name", "pk")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = (self.request.GET.get("q") or "").strip()
        return ctx


class PublicCompanyDetailView(DetailView):
    """MD059: Hiển thị thông tin công khai của doanh nghiệp đã xác minh (không lộ tệp pháp lý)."""

    template_name = "companies/public_detail.html"
    context_object_name = "company"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from apps.opportunities.models import Opportunity
        from apps.moderation.opportunity_services import public_queryset
        ctx["public_opportunities"] = public_queryset(
            Opportunity.objects.filter(company=self.object)
        ).order_by("-published_at", "-pk")
        return ctx

    def get_queryset(self):
        qs = get_public_companies_queryset()
        user = self.request.user
        if user.is_authenticated and user.role == UserRole.EMPLOYER and user.can_login:
            return CompanyProfile.objects.select_related("user").filter(
                Q(pk__in=qs.values("pk")) | Q(user=user)
            )
        return qs
