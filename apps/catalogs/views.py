"""Views quản lý danh mục dùng chung (MD088, MD089, MD090) — chỉ dành cho Admin."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, TemplateView, UpdateView

from apps.accounts.models import UserRole
from apps.accounts.permissions import RoleRequiredMixin

from .forms import MajorForm, PositionForm, SchoolForm, SkillForm
from .models import Major, Position, School, Skill
from .services import delete_catalog_item


class CatalogAdminMixin(RoleRequiredMixin):
    allowed_roles = (UserRole.ADMIN,)
    login_url = reverse_lazy("accounts:admin-login")

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated and user.is_active and user.status == "ACTIVE" and user.role == UserRole.ADMIN:
            model = getattr(self, "model", None)
            if model is None:
                allowed = any(user.has_perm(f"catalogs.view_{name}") for name in ("school", "major", "position", "skill"))
            else:
                action = "view"
                if isinstance(self, CreateView):
                    action = "add"
                elif isinstance(self, UpdateView):
                    action = "change"
                elif isinstance(self, BaseCatalogDeleteView):
                    action = "delete"
                allowed = user.has_perm(f"catalogs.{action}_{model._meta.model_name}")
            if not allowed:
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class CatalogIndexView(CatalogAdminMixin, TemplateView):
    template_name = "catalogs/index.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["counts"] = {
            "positions": Position.objects.count(),
            "skills": Skill.objects.count(),
            "schools": School.objects.count(),
            "majors": Major.objects.count(),
        }
        return ctx


class BaseCatalogListView(CatalogAdminMixin, ListView):
    template_name = "catalogs/list.html"
    context_object_name = "items"
    paginate_by = 15
    page_title = ""
    page_subtitle = ""
    create_url_name = ""
    edit_url_name = ""
    delete_url_name = ""
    columns: tuple[str, ...] = ()
    search_fields: tuple[str, ...] = ()

    def get_queryset(self):
        qs = super().get_queryset()
        q = (self.request.GET.get("q") or "").strip()
        if q and self.search_fields:
            cond = Q()
            for field in self.search_fields:
                cond |= Q(**{f"{field}__icontains": q})
            qs = qs.filter(cond)
        return qs.order_by("name", "pk")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            {
                "page_title": self.page_title,
                "page_subtitle": self.page_subtitle,
                "create_url_name": self.create_url_name,
                "edit_url_name": self.edit_url_name,
                "delete_url_name": self.delete_url_name,
                "columns": self.columns,
                "q": (self.request.GET.get("q") or "").strip(),
                "catalog_type": self.model.__name__.lower(),
            }
        )
        return ctx


class BaseCatalogCreateView(CatalogAdminMixin, CreateView):
    template_name = "catalogs/form.html"
    page_title = ""
    back_url_name = ""
    success_message = "Đã thêm mục danh mục mới."

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = self.page_title
        ctx["back_url_name"] = self.back_url_name
        ctx["submit_label"] = "Thêm mới"
        return ctx


class BaseCatalogUpdateView(CatalogAdminMixin, UpdateView):
    template_name = "catalogs/form.html"
    page_title = ""
    back_url_name = ""
    success_message = "Đã cập nhật mục danh mục."

    def form_valid(self, form):
        resp = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return resp

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = self.page_title
        ctx["back_url_name"] = self.back_url_name
        ctx["submit_label"] = "Lưu thay đổi"
        return ctx


class BaseCatalogDeleteView(CatalogAdminMixin, View):
    model = None
    redirect_url_name = ""
    deleted_message = "Đã xóa mục danh mục."

    def post(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk)
        try:
            delete_catalog_item(obj)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
        else:
            messages.success(request, self.deleted_message)
        return redirect(self.redirect_url_name)


# --- MD088: Lĩnh vực / Vị trí học việc ---
class PositionListView(BaseCatalogListView):
    model = Position
    page_title = "Danh mục lĩnh vực và vị trí học việc"
    page_subtitle = "Quản lý chuẩn vị trí tuyển dụng và lĩnh vực CNTT (MD088)."
    create_url_name = "catalogs:position-create"
    edit_url_name = "catalogs:position-edit"
    delete_url_name = "catalogs:position-delete"
    columns = ("Lĩnh vực", "Tên vị trí")
    search_fields = ("field", "name")


class PositionCreateView(BaseCatalogCreateView):
    model = Position
    form_class = PositionForm
    page_title = "Thêm vị trí học việc"
    back_url_name = "catalogs:position-list"
    success_url = reverse_lazy("catalogs:position-list")


class PositionUpdateView(BaseCatalogUpdateView):
    model = Position
    form_class = PositionForm
    page_title = "Cập nhật vị trí học việc"
    back_url_name = "catalogs:position-list"
    success_url = reverse_lazy("catalogs:position-list")


class PositionDeleteView(BaseCatalogDeleteView):
    model = Position
    redirect_url_name = "catalogs:position-list"


# --- MD089: Kỹ năng ---
class SkillListView(BaseCatalogListView):
    model = Skill
    page_title = "Danh mục kỹ năng"
    page_subtitle = "Quản lý danh mục kỹ năng chuyên môn dùng chung cho hồ sơ và tin học việc (MD089)."
    create_url_name = "catalogs:skill-create"
    edit_url_name = "catalogs:skill-edit"
    delete_url_name = "catalogs:skill-delete"
    columns = ("Nhóm kỹ năng", "Tên kỹ năng")
    search_fields = ("category", "name")


class SkillCreateView(BaseCatalogCreateView):
    model = Skill
    form_class = SkillForm
    page_title = "Thêm kỹ năng"
    back_url_name = "catalogs:skill-list"
    success_url = reverse_lazy("catalogs:skill-list")


class SkillUpdateView(BaseCatalogUpdateView):
    model = Skill
    form_class = SkillForm
    page_title = "Cập nhật kỹ năng"
    back_url_name = "catalogs:skill-list"
    success_url = reverse_lazy("catalogs:skill-list")


class SkillDeleteView(BaseCatalogDeleteView):
    model = Skill
    redirect_url_name = "catalogs:skill-list"


# --- MD090: Trường & Ngành học ---
class SchoolListView(BaseCatalogListView):
    model = School
    page_title = "Danh mục trường học"
    page_subtitle = "Quản lý danh sách trường đại học/cao đẳng (MD090)."
    create_url_name = "catalogs:school-create"
    edit_url_name = "catalogs:school-edit"
    delete_url_name = "catalogs:school-delete"
    columns = ("Tên trường", "Địa chỉ")
    search_fields = ("name", "address")


class SchoolCreateView(BaseCatalogCreateView):
    model = School
    form_class = SchoolForm
    page_title = "Thêm trường học"
    back_url_name = "catalogs:school-list"
    success_url = reverse_lazy("catalogs:school-list")


class SchoolUpdateView(BaseCatalogUpdateView):
    model = School
    form_class = SchoolForm
    page_title = "Cập nhật trường học"
    back_url_name = "catalogs:school-list"
    success_url = reverse_lazy("catalogs:school-list")


class SchoolDeleteView(BaseCatalogDeleteView):
    model = School
    redirect_url_name = "catalogs:school-list"


class MajorListView(BaseCatalogListView):
    model = Major
    page_title = "Danh mục ngành học"
    page_subtitle = "Quản lý các ngành đào tạo theo từng trường (MD090)."
    create_url_name = "catalogs:major-create"
    edit_url_name = "catalogs:major-edit"
    delete_url_name = "catalogs:major-delete"
    columns = ("Trường học", "Tên ngành")
    search_fields = ("name", "school__name")

    def get_queryset(self):
        return super().get_queryset().select_related("school")


class MajorCreateView(BaseCatalogCreateView):
    model = Major
    form_class = MajorForm
    page_title = "Thêm ngành học"
    back_url_name = "catalogs:major-list"
    success_url = reverse_lazy("catalogs:major-list")


class MajorUpdateView(BaseCatalogUpdateView):
    model = Major
    form_class = MajorForm
    page_title = "Cập nhật ngành học"
    back_url_name = "catalogs:major-list"
    success_url = reverse_lazy("catalogs:major-list")


class MajorDeleteView(BaseCatalogDeleteView):
    model = Major
    redirect_url_name = "catalogs:major-list"
