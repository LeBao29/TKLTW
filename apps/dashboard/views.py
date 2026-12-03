from django.http import HttpResponse
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.models import UserRole
from apps.accounts.permissions import RoleRequiredMixin
from . import services


class AdminDashboardMixin(RoleRequiredMixin):
    allowed_roles = (UserRole.ADMIN,)


class AdminOverviewView(AdminDashboardMixin, TemplateView):
    """Màn hình 09-admin: Tổng quan hệ thống & Công việc cần xử lý."""

    template_name = "dashboard/overview.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["metrics"] = services.get_overview_metrics()
        return ctx


class SystemStatisticsView(AdminDashboardMixin, TemplateView):
    """MD091 & MD092: Thống kê người dùng, tin học việc và hồ sơ ứng tuyển."""

    template_name = "dashboard/statistics.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        date_from = (self.request.GET.get("date_from") or "").strip()
        date_to = (self.request.GET.get("date_to") or "").strip()
        ctx["date_from"] = date_from
        ctx["date_to"] = date_to
        ctx["user_stats"] = services.get_user_statistics(date_from, date_to)
        ctx["opp_stats"] = services.get_opportunity_and_application_statistics(date_from, date_to)
        return ctx


class ExportStatisticsView(AdminDashboardMixin, View):
    """MD093: Xuất báo cáo thống kê ra CSV hoặc XLSX."""

    def get(self, request):
        report_type = request.GET.get("type", "users")
        fmt = request.GET.get("format", "csv").lower()
        date_from = (request.GET.get("date_from") or "").strip() or None
        date_to = (request.GET.get("date_to") or "").strip() or None

        if fmt == "xlsx":
            filename, payload = services.export_statistics_xlsx(report_type, date_from, date_to)
            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            filename, payload = services.export_statistics_csv(report_type, date_from, date_to)
            content_type = "text/csv; charset=utf-8"

        response = HttpResponse(payload, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
