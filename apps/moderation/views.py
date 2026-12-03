from django.apps import apps
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, ListView, TemplateView

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.permissions import RoleRequiredMixin
from . import services
from .forms import (
    CreateAdminAccountForm,
    LockUserForm,
    OpportunityModerationForm,
    ReportSubmitForm,
    ResolveReportForm,
    ReviewDecisionForm,
    UserPermissionForm,
)
from .models import AuditLog, Report, ReportStatus


class AdminModerationMixin(RoleRequiredMixin):
    allowed_roles = (UserRole.ADMIN,)


def _get_model_or_none(app_label: str, model_name: str):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


# ---------------------------------------------------------------------------
# MD075: Quản lý tài khoản sinh viên (Xem / Khóa / Mở khóa)
# ---------------------------------------------------------------------------
class StudentAccountListView(AdminModerationMixin, ListView):
    template_name = "moderation/student_list.html"
    context_object_name = "students"
    paginate_by = 15

    def get_queryset(self):
        qs = User.objects.filter(role=UserRole.STUDENT).order_by("-created_at")
        q = (self.request.GET.get("q") or "").strip()
        status = (self.request.GET.get("status") or "").strip()
        if q:
            qs = qs.filter(Q(email__icontains=q) | Q(phone__icontains=q))
        if status in UserStatus.values:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["status_choices"] = UserStatus.choices
        ctx["lock_form"] = LockUserForm()
        return ctx


class ToggleUserLockView(AdminModerationMixin, View):
    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        action_type = request.POST.get("action")
        lock = action_type == "lock"
        form = LockUserForm(request.POST)
        next_url = request.POST.get("next") or (
            reverse("moderation:student-list")
            if target.role == UserRole.STUDENT
            else reverse("moderation:company-list")
        )
        if not form.is_valid():
            messages.error(request, "Vui lòng nhập lý do hợp lệ (tối thiểu 5 ký tự).")
            return redirect(next_url)
        try:
            services.toggle_user_lock(
                actor=request.user,
                target_user=target,
                lock=lock,
                reason=form.cleaned_data["reason"],
            )
            messages.success(
                request,
                f"Đã {'khóa' if lock else 'mở khóa'} tài khoản {target.email} thành công.",
            )
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect(next_url)


# ---------------------------------------------------------------------------
# MD076: Xác minh bằng cấp, chứng chỉ sinh viên
# ---------------------------------------------------------------------------
class CertificateModerationListView(AdminModerationMixin, TemplateView):
    template_name = "moderation/certificate_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cert_model = _get_model_or_none("students", "Certificate")
        status = (self.request.GET.get("status") or "PENDING").strip()
        ctx["current_status"] = status
        ctx["review_form"] = ReviewDecisionForm()
        if not cert_model:
            ctx["model_missing"] = True
            ctx["page_obj"] = None
            return ctx
        qs = cert_model.objects.select_related("student__user").order_by("-created_at")
        if status in ("PENDING", "VERIFIED", "REJECTED"):
            qs = qs.filter(status=status)
        paginator = Paginator(qs, 15)
        ctx["page_obj"] = paginator.get_page(self.request.GET.get("page"))
        return ctx


class ReviewCertificateView(AdminModerationMixin, View):
    def post(self, request, pk):
        cert_model = _get_model_or_none("students", "Certificate")
        if not cert_model:
            raise Http404("Chưa tích hợp model Certificate.")
        cert = get_object_or_404(cert_model, pk=pk)
        form = ReviewDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Dữ liệu xác minh không hợp lệ (nhớ nhập lý do nếu từ chối).")
            return redirect("moderation:certificate-list")
        try:
            services.review_certificate(
                actor=request.user,
                certificate=cert,
                decision=form.cleaned_data["decision"],
                note=form.cleaned_data["note"],
            )
            messages.success(request, "Đã cập nhật trạng thái xác minh bằng cấp/chứng chỉ.")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect("moderation:certificate-list")


# ---------------------------------------------------------------------------
# MD078 & MD079: Xác thực & Quản lý tài khoản Doanh nghiệp
# ---------------------------------------------------------------------------
class CompanyModerationListView(AdminModerationMixin, TemplateView):
    template_name = "moderation/company_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        comp_model = _get_model_or_none("companies", "CompanyProfile")
        q = (self.request.GET.get("q") or "").strip()
        status = (self.request.GET.get("status") or "").strip()
        ctx["q"] = q
        ctx["current_status"] = status
        ctx["verify_form"] = ReviewDecisionForm()
        ctx["lock_form"] = LockUserForm()

        if not comp_model:
            # Fallback hiển thị danh sách User có role EMPLOYER nếu app companies chưa migrate
            qs = User.objects.filter(role=UserRole.EMPLOYER).order_by("-created_at")
            if q:
                qs = qs.filter(Q(email__icontains=q) | Q(phone__icontains=q))
            ctx["fallback_users"] = Paginator(qs, 15).get_page(self.request.GET.get("page"))
            ctx["page_obj"] = None
            return ctx

        qs = comp_model.objects.select_related("user").prefetch_related("legal_documents").order_by("-created_at")
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(tax_code__icontains=q) | Q(user__email__icontains=q))
        if status in ("PENDING", "VERIFIED", "REJECTED"):
            qs = qs.filter(status=status)
        ctx["page_obj"] = Paginator(qs, 15).get_page(self.request.GET.get("page"))
        return ctx


class VerifyCompanyView(AdminModerationMixin, View):
    def post(self, request, pk):
        comp_model = _get_model_or_none("companies", "CompanyProfile")
        if not comp_model:
            raise Http404("Chưa tích hợp model CompanyProfile.")
        comp = get_object_or_404(comp_model, pk=pk)
        form = ReviewDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Vui lòng chọn quyết định và nhập lý do nếu từ chối.")
            return redirect("moderation:company-list")
        try:
            services.verify_company(
                actor=request.user,
                company=comp,
                decision=form.cleaned_data["decision"],
                note=form.cleaned_data["note"],
            )
            messages.success(request, f"Đã cập nhật trạng thái xác thực doanh nghiệp '{comp.name}'.")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect("moderation:company-list")


# ---------------------------------------------------------------------------
# MD031, MD083, MD084, MD085: Theo dõi & Kiểm duyệt tin học việc toàn hệ thống
# ---------------------------------------------------------------------------
class OpportunityModerationListView(AdminModerationMixin, TemplateView):
    template_name = "moderation/opportunity_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        opp_model = _get_model_or_none("opportunities", "Opportunity")
        q = (self.request.GET.get("q") or "").strip()
        status = (self.request.GET.get("status") or "").strip()
        date_from = (self.request.GET.get("date_from") or "").strip()
        date_to = (self.request.GET.get("date_to") or "").strip()

        ctx["q"] = q
        ctx["current_status"] = status
        ctx["date_from"] = date_from
        ctx["date_to"] = date_to
        ctx["mod_form"] = OpportunityModerationForm()

        if not opp_model:
            ctx["model_missing"] = True
            ctx["page_obj"] = None
            return ctx

        qs = opp_model.objects.select_related("company", "position").order_by("-created_at")
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(company__name__icontains=q))
        if status:
            qs = qs.filter(status=status)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        ctx["page_obj"] = Paginator(qs, 15).get_page(self.request.GET.get("page"))
        return ctx


class ModerateOpportunityView(AdminModerationMixin, View):
    def post(self, request, pk):
        opp_model = _get_model_or_none("opportunities", "Opportunity")
        if not opp_model:
            raise Http404("Chưa tích hợp model Opportunity.")
        opp = get_object_or_404(opp_model, pk=pk)
        form = OpportunityModerationForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Dữ liệu kiểm duyệt không hợp lệ (nhớ nhập lý do nếu từ chối/gỡ tin).")
            return redirect("moderation:opportunity-list")
        try:
            services.moderate_opportunity(
                actor=request.user,
                opportunity=opp,
                decision=form.cleaned_data["decision"],
                reason=form.cleaned_data["reason"],
            )
            messages.success(request, f"Đã cập nhật trạng thái tin '{opp.title}'.")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect("moderation:opportunity-list")


# ---------------------------------------------------------------------------
# MD077 & MD080: Sinh viên / Doanh nghiệp gửi báo cáo vi phạm
# ---------------------------------------------------------------------------
class ReportCreateView(RoleRequiredMixin, FormView):
    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)
    template_name = "moderation/report_form.html"
    form_class = ReportSubmitForm

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("user_id"):
            initial["target_type"] = "USER"
            initial["target_user_id"] = self.request.GET.get("user_id")
        elif self.request.GET.get("opportunity_id"):
            initial["target_type"] = "OPPORTUNITY"
            initial["target_opportunity_id"] = self.request.GET.get("opportunity_id")
        return initial

    def form_valid(self, form):
        try:
            report = services.submit_report(
                reporter=self.request.user,
                title=form.cleaned_data["title"],
                reason=form.cleaned_data["reason"],
                target_user=form.cleaned_data.get("resolved_target_user"),
                target_opportunity=form.cleaned_data.get("resolved_target_opportunity"),
                evidence=form.cleaned_data.get("evidence"),
            )
            messages.success(
                self.request,
                f"Đã gửi báo cáo vi phạm thành công (Mã báo cáo: #{report.pk}). Quản trị viên sẽ xem xét và phản hồi.",
            )
            return redirect("moderation:my-reports")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            form.add_error(None, msg)
            return self.form_invalid(form)


class MyReportListView(RoleRequiredMixin, ListView):
    allowed_roles = (UserRole.STUDENT, UserRole.EMPLOYER)
    template_name = "moderation/my_reports.html"
    context_object_name = "reports"
    paginate_by = 15

    def get_queryset(self):
        return Report.objects.filter(reporter=self.request.user).order_by("-created_at")


# ---------------------------------------------------------------------------
# MD086 & MD087: Admin tiếp nhận, xử lý và phản hồi báo cáo vi phạm
# ---------------------------------------------------------------------------
class AdminReportListView(AdminModerationMixin, ListView):
    template_name = "moderation/report_list.html"
    context_object_name = "reports"
    paginate_by = 15

    def get_queryset(self):
        qs = Report.objects.select_related("reporter", "target_user", "target_opportunity", "assigned_to").order_by("-created_at")
        status = (self.request.GET.get("status") or "").strip()
        if status in ReportStatus.values:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["status_choices"] = ReportStatus.choices
        ctx["resolve_form"] = ResolveReportForm()
        return ctx


class ResolveReportView(AdminModerationMixin, View):
    def post(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        form = ResolveReportForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Vui lòng nhập đầy đủ trạng thái và nội dung phản hồi xử lý.")
            return redirect("moderation:report-list")
        try:
            services.resolve_report(
                actor=request.user,
                report=report,
                status=form.cleaned_data["status"],
                resolution=form.cleaned_data["resolution"],
            )
            messages.success(request, f"Đã cập nhật xử lý báo cáo #{report.pk} và gửi phản hồi.")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect("moderation:report-list")


# ---------------------------------------------------------------------------
# MD081 & MD082: Quản lý tài khoản Quản trị viên & Phân quyền
# ---------------------------------------------------------------------------
class AdminRoleListView(AdminModerationMixin, ListView):
    template_name = "moderation/role_list.html"
    context_object_name = "admins"
    paginate_by = 15

    def get_queryset(self):
        return User.objects.filter(role=UserRole.ADMIN).prefetch_related("groups", "user_permissions").order_by("-created_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["create_form"] = CreateAdminAccountForm()
        return ctx


class CreateAdminAccountView(AdminModerationMixin, View):
    def post(self, request):
        form = CreateAdminAccountForm(request.POST)
        if not form.is_valid():
            for field, errs in form.errors.items():
                for err in errs:
                    messages.error(request, f"{field}: {err}")
            return redirect("moderation:role-list")
        try:
            new_admin = services.create_admin_account(
                actor=request.user,
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
                phone=form.cleaned_data.get("phone"),
                is_superuser=form.cleaned_data.get("is_superuser", False),
            )
            messages.success(request, f"Đã tạo tài khoản quản trị viên {new_admin.email}.")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
        return redirect("moderation:role-list")


class EditUserPermissionView(AdminModerationMixin, View):
    template_name = "moderation/role_edit.html"

    def get(self, request, pk):
        target = get_object_or_404(User, pk=pk, role=UserRole.ADMIN)
        form = UserPermissionForm(
            initial={
                "groups": target.groups.all(),
                "permissions": target.user_permissions.all(),
            }
        )
        return render(request, self.template_name, {"target_admin": target, "form": form})

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk, role=UserRole.ADMIN)
        form = UserPermissionForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"target_admin": target, "form": form})
        try:
            services.update_user_permissions(
                actor=request.user,
                target_user=target,
                group_ids=[g.id for g in form.cleaned_data["groups"]],
                permission_ids=[p.id for p in form.cleaned_data["permissions"]],
            )
            messages.success(request, f"Đã cập nhật phân quyền cho {target.email}.")
            return redirect("moderation:role-list")
        except (ValidationError, PermissionDenied) as exc:
            msg = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            messages.error(request, msg)
            return render(request, self.template_name, {"target_admin": target, "form": form})


# ---------------------------------------------------------------------------
# Nhật ký AuditLog cho Admin tra cứu minh bạch
# ---------------------------------------------------------------------------
class AuditLogListView(AdminModerationMixin, ListView):
    template_name = "moderation/audit_list.html"
    context_object_name = "logs"
    paginate_by = 25

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor").order_by("-created_at")
        action = (self.request.GET.get("action") or "").strip()
        if action:
            qs = qs.filter(action__icontains=action)
        return qs
