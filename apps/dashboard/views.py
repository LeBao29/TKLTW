import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from apps.accounts import throttle
from apps.accounts.audit import log_event
from apps.accounts.permissions import AdminPermissionRequiredMixin

from . import periods, reports
from .forms import StatsFilterForm
from .overview import build_overview

logger = logging.getLogger(__name__)
VIEW_PERM, EXPORT_PERM = "dashboard.view_statistics", "dashboard.export_statistics"
EXPORT_LIMIT_PER_HOUR = 20


class OverviewView(AdminPermissionRequiredMixin, TemplateView):
    """Mọi quản trị viên đang hoạt động đều vào được; từng khối chỉ hiện khi có quyền tương ứng."""

    template_name = "dashboard/overview.html"

    def has_required_permission(self, user) -> bool:
        return True

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(build_overview(self.request.user))
        return ctx


class StatisticsView(AdminPermissionRequiredMixin, TemplateView):
    permission_required = VIEW_PERM
    template_name = "dashboard/statistics.html"
    slug = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = periods.today_vn()
        month_query = {"date_from": today.replace(day=1).isoformat(), "date_to": today.isoformat(), "granularity": "day"}
        year_query = {"date_from": today.replace(month=1, day=1).isoformat(), "date_to": today.isoformat(), "granularity": "month"}
        query = self.request.GET
        if self.slug == "trends" and not query:
            query = month_query
        form = StatsFilterForm(query)
        report, error, export_query = None, False, ""
        if form.is_valid():
            rng, granularity = form.cleaned_data["range"], form.cleaned_data["granularity"]
            try:
                report = reports.build_report(self.slug, rng, granularity)
            except Exception:  # noqa: BLE001 - lỗi truy vấn: báo người dùng và ghi log, không làm hỏng trang
                logger.exception("Lỗi tổng hợp thống kê %s", self.slug)
                log_event("statistics_failed", actor=self.request.user, request=self.request, report=self.slug)
                error = True
            export_query = f"date_from={rng.start:%Y-%m-%d}&date_to={rng.end:%Y-%m-%d}&granularity={granularity}"
        ctx.update(
            form=form, report=report, error=error, slug=self.slug, titles=reports.TITLES,
            tabs=[(slug, title, reverse(f"dashboard:{slug}")) for slug, title in reports.TITLES.items()],
            can_export=self.request.user.has_perm(EXPORT_PERM), export_query=export_query,
        )
        if self.slug == "trends":
            ctx.update(month_query=urlencode(month_query), year_query=urlencode(year_query))
            if report:
                ctx["trend_data"] = {"labels": report.tables[1].headers[1:], "rows": report.tables[1].rows}
                ctx["trend_totals"] = report.tables[0].rows
        return ctx


class TrendsStatisticsView(StatisticsView):
    slug = "trends"


class UsersStatisticsView(StatisticsView):
    slug = "users"


class OpportunitiesStatisticsView(StatisticsView):
    slug = "opportunities"


class ApplicationsStatisticsView(StatisticsView):
    slug = "applications"


class ExportView(AdminPermissionRequiredMixin, View):
    """MD093: xuất đúng bộ lọc đang áp dụng. Cần cả quyền xem và quyền xuất."""

    permission_required = EXPORT_PERM

    def has_required_permission(self, user) -> bool:
        return user.has_perm(VIEW_PERM) and user.has_perm(EXPORT_PERM)

    def get(self, request, report, fmt):
        if report not in reports.BUILDERS or fmt not in reports.EXPORTERS:
            raise Http404
        back = reverse(f"dashboard:{report}")
        if request.GET:
            back += "?" + request.GET.urlencode()
        form = StatsFilterForm(request.GET)
        if not form.is_valid():
            messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
            return redirect(back)
        key = f"u{request.user.pk}"
        if throttle.is_blocked("stats_export", key, EXPORT_LIMIT_PER_HOUR):
            messages.error(request, "Bạn đã xuất quá nhiều báo cáo. Vui lòng thử lại sau.")
            return redirect(back)
        throttle.hit("stats_export", key, 3600)
        rng, granularity = form.cleaned_data["range"], form.cleaned_data["granularity"]
        try:
            built = reports.build_report(report, rng, granularity)
            content, content_type, filename = reports.export_report(built, fmt)
        except reports.ExportError as exc:
            messages.warning(request, str(exc))
            return redirect(back)
        except Exception:  # noqa: BLE001
            logger.exception("Lỗi xuất báo cáo %s/%s", report, fmt)
            log_event("statistics_export_failed", actor=request.user, request=request, report=report, format=fmt)
            messages.error(request, "Không thể xuất báo cáo lúc này. Vui lòng thử lại sau.")
            return redirect(back)
        log_event("statistics_exported", actor=request.user, request=request, report=report, format=fmt,
                  date_from=str(rng.start), date_to=str(rng.end), granularity=granularity, rows=built.row_count())
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
