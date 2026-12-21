"""Giao diện quản trị tài khoản (MD075, MD079, MD081, MD082). Layout: layouts/admin.html (Gia Bảo)."""
from django.apps import apps
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, ListView, TemplateView

from . import admin_profiles, rbac
from .admin_forms import AccountFilterForm, AccountStatusForm, AdminCreateForm, GroupPermissionsForm, UserAccessForm
from .admin_services import AdminActionError, change_account_status, create_admin_account, remove_admin_account, set_group_permissions, set_user_access
from .models import User, UserRole
from .permissions import AdminPermissionRequiredMixin

KINDS = {
    "student": {"role": UserRole.STUDENT, "perm": "accounts.manage_students", "label": "sinh viên", "list": "accounts_admin:student-list"},
    "employer": {"role": UserRole.EMPLOYER, "perm": "accounts.manage_companies", "label": "doanh nghiệp", "list": "accounts_admin:employer-list"},
}


class KindMixin(AdminPermissionRequiredMixin):
    kind = ""

    @property
    def permission_required(self):  # type: ignore[override]
        return KINDS[self.kind]["perm"]

    def kind_context(self):
        return {"kind": self.kind, "kind_label": KINDS[self.kind]["label"], "list_url": reverse(KINDS[self.kind]["list"])}


def _flash_error(request, exc: AdminActionError):
    messages.error(request, exc.message)


# ------------------------------------------------------------------ MD075 / MD079
class AccountListView(KindMixin, ListView):
    template_name = "accounts/admin/account_list.html"
    context_object_name = "accounts"

    def get_filter_form(self):
        return AccountFilterForm(self.request.GET or None)

    def get_paginate_by(self, queryset):
        form = self.get_filter_form()
        return form.cleaned_data.get("per_page") or 20 if form.is_valid() else 20

    def get_queryset(self):
        qs = User.objects.filter(role=KINDS[self.kind]["role"]).order_by("-created_at", "-pk")
        app_label, _ = admin_profiles.PROFILE_MODELS[self.kind]
        has_profile_app = apps.is_installed(f"apps.{app_label}")
        if has_profile_app:
            profile_field = "studentprofile__full_name" if self.kind == "student" else "companyprofile__name"
            qs = qs.annotate(profile_name=F(profile_field))
        form = self.get_filter_form()
        if form.is_valid():
            if q := form.cleaned_data.get("q", "").strip():
                condition = Q(email__icontains=q) | Q(phone__icontains=q)
                if has_profile_app:
                    condition |= Q(profile_name__icontains=q)
                qs = qs.filter(condition)
            if status := form.cleaned_data.get("status"):
                qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        counts = dict(User.objects.filter(role=KINDS[self.kind]["role"]).values_list("status").annotate(n=Count("pk")))
        ctx.update(self.kind_context(), filter_form=self.get_filter_form(), status_counts=counts)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class AccountDetailView(KindMixin, TemplateView):
    template_name = "accounts/admin/account_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        account = get_object_or_404(User, pk=self.kwargs["pk"], role=KINDS[self.kind]["role"])
        history = []
        try:
            audit = apps.get_model("moderation", "AuditLog")
            history = audit.objects.filter(target_type="accounts.User", target_id=account.pk).select_related("actor")[:20]
        except LookupError:
            pass
        action = "unlock" if account.status == "LOCKED" else "lock"
        status_url = reverse(f"accounts_admin:{self.kind}-status", args=[account.pk, action])
        ctx.update(self.kind_context(), account=account, history=history, status_url=status_url,
                   status_form=AccountStatusForm())
        ctx.update(admin_profiles.profile_context(self.kind, account))
        return ctx


class AccountProfileFileView(KindMixin, View):
    def get(self, request, pk, file_kind, file_id):
        account = get_object_or_404(User, pk=pk, role=KINDS[self.kind]["role"])
        return admin_profiles.serve_profile_file(request, self.kind, account, file_kind, file_id)


class AccountStatusView(KindMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk, action):
        if action not in ("lock", "unlock"):
            raise Http404
        form = AccountStatusForm(request.POST)
        detail_url = reverse(f"accounts_admin:{self.kind}-detail", args=[pk])
        if not form.is_valid():
            messages.error(request, " ".join(form.errors["reason"]))
            return redirect(detail_url)
        try:
            account = change_account_status(
                actor=request.user, target_id=pk, role=KINDS[self.kind]["role"],
                action=action, reason=form.cleaned_data["reason"], request=request,
            )
        except AdminActionError as exc:
            if exc.code == "not_found":
                raise Http404 from exc
            _flash_error(request, exc)
        else:
            messages.success(request, f"Đã {'khóa' if action == 'lock' else 'mở khóa'} tài khoản {account.email}.")
        return redirect(detail_url)


# ---------------------------------------------------------------------- MD081
class AdminCreateView(AdminPermissionRequiredMixin, FormView):
    permission_required = "accounts.create_admin_account"
    template_name = "accounts/admin/admin_create.html"
    form_class = AdminCreateForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["actor"] = self.request.user
        return kwargs

    def form_valid(self, form):
        try:
            result = create_admin_account(
                actor=self.request.user,
                email=form.cleaned_data["email"],
                phone=form.cleaned_data["phone"],
                group_ids=[g.pk for g in form.cleaned_data["groups"]],
                request=self.request,
            )
        except AdminActionError as exc:
            form.add_error(None, exc.message)
            return self.form_invalid(form)
        if result.email_sent:
            messages.success(self.request, f"Đã tạo tài khoản quản trị {result.user.email} và gửi hướng dẫn đặt mật khẩu.")
        else:
            messages.warning(
                self.request,
                f"Đã tạo tài khoản {result.user.email} nhưng chưa gửi được email. Hãy nhờ người dùng dùng chức năng Quên mật khẩu.",
            )
        return redirect("accounts_admin:admin-create")  # người tạo có thể không có quyền xem danh sách admin


# ---------------------------------------------------------------------- MD082
class AdminUserListView(AdminPermissionRequiredMixin, ListView):
    permission_required = "accounts.manage_permissions"
    template_name = "accounts/admin/admin_list.html"
    context_object_name = "admins"
    paginate_by = 20

    def get_queryset(self):
        return User.objects.filter(role=UserRole.ADMIN, admin_removed_at__isnull=self.request.GET.get("removed") != "1").prefetch_related("groups").order_by("email")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["show_removed"] = self.request.GET.get("removed") == "1"
        ctx["querystring"] = "removed=1" if ctx["show_removed"] else ""
        return ctx


class AdminRemoveView(AdminPermissionRequiredMixin, FormView):
    template_name = "accounts/admin/admin_remove.html"
    form_class = AccountStatusForm

    def has_required_permission(self, user):
        return user.is_superuser

    def get_target(self):
        target = get_object_or_404(User, pk=self.kwargs["pk"], role=UserRole.ADMIN,
                                   admin_removed_at__isnull=True)
        if target.is_superuser or target.pk == self.request.user.pk:
            raise PermissionDenied
        return target

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["target"] = self.get_target()
        return ctx

    def form_valid(self, form):
        target = self.get_target()
        try:
            remove_admin_account(actor=self.request.user, target_id=target.pk,
                                 reason=form.cleaned_data["reason"], request=self.request)
        except AdminActionError as exc:
            if exc.code == "forbidden":
                raise PermissionDenied from exc
            if exc.code == "not_found":
                raise Http404 from exc
            form.add_error(None, exc.message)
            return self.form_invalid(form)
        messages.success(self.request, f"Đã xóa quản trị viên {target.email} khỏi hệ thống quản trị.")
        return redirect("accounts_admin:admin-list")


class UserAccessView(AdminPermissionRequiredMixin, FormView):
    permission_required = "accounts.manage_permissions"
    template_name = "accounts/admin/user_access.html"
    form_class = UserAccessForm

    def dispatch(self, request, *args, **kwargs):
        self.target = None
        return super().dispatch(request, *args, **kwargs)

    def get_target(self):
        if self.target is None:
            self.target = get_object_or_404(User, pk=self.kwargs["pk"], role=UserRole.ADMIN, admin_removed_at__isnull=True)
        return self.target

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(target=self.get_target(), actor=self.request.user)
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["target"] = self.get_target()
        return ctx

    def form_valid(self, form):
        try:
            set_user_access(
                actor=self.request.user, target_id=self.get_target().pk,
                group_ids=[g.pk for g in form.cleaned_data["groups"]],
                codes=form.cleaned_data["permissions"], request=self.request,
            )
        except AdminActionError as exc:
            form.add_error(None, exc.message)
            return self.form_invalid(form)
        messages.success(self.request, "Đã cập nhật quyền truy cập.")
        return redirect("accounts_admin:admin-list")


class GroupListView(AdminPermissionRequiredMixin, TemplateView):
    permission_required = "accounts.manage_permissions"
    template_name = "accounts/admin/group_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["groups"] = [
            {"group": g, "labels": [rbac.LABELS[c] for c in sorted(rbac.group_codes(g)) if c in rbac.LABELS],
             "managed": rbac.group_is_managed(g)}
            for g in Group.objects.order_by("name")
        ]
        return ctx


class GroupEditView(AdminPermissionRequiredMixin, FormView):
    permission_required = "accounts.manage_permissions"
    template_name = "accounts/admin/group_edit.html"
    form_class = GroupPermissionsForm

    def dispatch(self, request, *args, **kwargs):
        self.group = None
        return super().dispatch(request, *args, **kwargs)

    def get_group(self):
        if self.group is None:
            self.group = get_object_or_404(Group, pk=self.kwargs["pk"])
        return self.group

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(group=self.get_group(), actor=self.request.user)
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["group"] = self.get_group()
        return ctx

    def form_valid(self, form):
        try:
            set_group_permissions(
                actor=self.request.user, group=self.get_group(),
                codes=form.cleaned_data["permissions"], request=self.request,
            )
        except AdminActionError as exc:
            form.add_error(None, exc.message)
            return self.form_invalid(form)
        messages.success(self.request, "Đã cập nhật quyền của nhóm.")
        return redirect("accounts_admin:group-list")


class StudentListView(AccountListView): kind = "student"
class EmployerListView(AccountListView): kind = "employer"
class StudentDetailView(AccountDetailView): kind = "student"
class EmployerDetailView(AccountDetailView): kind = "employer"
class StudentStatusView(AccountStatusView): kind = "student"
class EmployerStatusView(AccountStatusView): kind = "employer"

class StudentProfileFileView(AccountProfileFileView): kind = "student"
class EmployerProfileFileView(AccountProfileFileView): kind = "employer"
