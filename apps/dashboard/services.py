"""Nghiệp vụ Thống kê hệ thống và Xuất báo cáo (MD091, MD092, MD093).

Truy vấn trực tiếp các bảng nguồn (accounts, students, companies, opportunities, applications, moderation)
và hỗ trợ xuất CSV / XLSX chuẩn theo ROADMAP mục 6.1 & 7.3 (09-admin).
"""
import csv
import io
from datetime import datetime, time
from django.apps import apps
from django.db.models import Count
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.accounts.models import User, UserRole, UserStatus
from apps.moderation.models import Report, ReportStatus


def _get_model(app_label: str, model_name: str):
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


def _parse_date_range(date_from_str: str | None, date_to_str: str | None):
    d_from = parse_date(date_from_str) if date_from_str else None
    d_to = parse_date(date_to_str) if date_to_str else None
    dt_from = timezone.make_aware(datetime.combine(d_from, time.min)) if d_from else None
    dt_to = timezone.make_aware(datetime.combine(d_to, time.max)) if d_to else None
    return d_from, d_to, dt_from, dt_to


def get_overview_metrics() -> dict:
    """Số liệu tổng quan cho màn hình 09-admin (Tổng quan hệ thống & Công việc cần xử lý)."""
    student_count = User.objects.filter(role=UserRole.STUDENT).count()
    employer_count = User.objects.filter(role=UserRole.EMPLOYER).count()

    opp_model = _get_model("opportunities", "Opportunity")
    comp_model = _get_model("companies", "CompanyProfile")
    app_model = _get_model("applications", "Application")

    total_opportunities = opp_model.objects.count() if opp_model else 0
    pending_opportunities = opp_model.objects.filter(status="PENDING").count() if opp_model else 0
    pending_companies = (
        comp_model.objects.filter(status="PENDING").count()
        if comp_model
        else User.objects.filter(role=UserRole.EMPLOYER, status=UserStatus.PENDING).count()
    )
    open_reports = Report.objects.filter(status__in=[ReportStatus.OPEN, ReportStatus.IN_REVIEW]).count()
    total_applications = app_model.objects.count() if app_model else 0

    return {
        "student_count": student_count,
        "employer_count": employer_count,
        "total_opportunities": total_opportunities,
        "pending_opportunities": pending_opportunities,
        "pending_companies": pending_companies,
        "open_reports": open_reports,
        "total_applications": total_applications,
    }


def get_user_statistics(date_from: str | None = None, date_to: str | None = None) -> dict:
    """MD091: Thống kê người dùng theo khoảng thời gian, vai trò và trạng thái."""
    d_from, d_to, dt_from, dt_to = _parse_date_range(date_from, date_to)
    qs = User.objects.all()
    if dt_from:
        qs = qs.filter(created_at__gte=dt_from)
    if dt_to:
        qs = qs.filter(created_at__lte=dt_to)

    total = qs.count()
    by_role_raw = dict(qs.values_list("role").annotate(c=Count("id")))
    by_status_raw = dict(qs.values_list("status").annotate(c=Count("id")))

    role_rows = [
        {"code": code, "label": label, "count": by_role_raw.get(code, 0)}
        for code, label in UserRole.choices
    ]
    status_rows = [
        {"code": code, "label": label, "count": by_status_raw.get(code, 0)}
        for code, label in UserStatus.choices
    ]
    return {
        "date_from": d_from,
        "date_to": d_to,
        "total_users": total,
        "by_role": role_rows,
        "by_status": status_rows,
    }


def get_opportunity_and_application_statistics(date_from: str | None = None, date_to: str | None = None) -> dict:
    """MD092: Thống kê tin học việc và hồ sơ ứng tuyển theo khoảng thời gian."""
    d_from, d_to, dt_from, dt_to = _parse_date_range(date_from, date_to)
    opp_model = _get_model("opportunities", "Opportunity")
    app_model = _get_model("applications", "Application")

    opp_rows = []
    total_opps = 0
    if opp_model:
        opp_qs = opp_model.objects.all()
        if dt_from:
            opp_qs = opp_qs.filter(created_at__gte=dt_from)
        if dt_to:
            opp_qs = opp_qs.filter(created_at__lte=dt_to)
        total_opps = opp_qs.count()
        opp_grouped = opp_qs.values("status").annotate(count=Count("id")).order_by("status")
        opp_rows = [{"status": r["status"], "count": r["count"]} for r in opp_grouped]

    app_rows = []
    total_apps = 0
    if app_model:
        app_qs = app_model.objects.all()
        if dt_from:
            app_qs = app_qs.filter(created_at__gte=dt_from)
        if dt_to:
            app_qs = app_qs.filter(created_at__lte=dt_to)
        total_apps = app_qs.count()
        app_grouped = app_qs.values("status").annotate(count=Count("id")).order_by("status")
        app_rows = [{"status": r["status"], "count": r["count"]} for r in app_grouped]

    return {
        "date_from": d_from,
        "date_to": d_to,
        "total_opportunities": total_opps,
        "opportunities_by_status": opp_rows,
        "total_applications": total_apps,
        "applications_by_status": app_rows,
    }


def build_report_rows(report_type: str, date_from: str | None = None, date_to: str | None = None) -> tuple[str, list[str], list[list]]:
    """Chuẩn bị bảng dữ liệu xuất báo cáo MD093 (không lộ thông tin nhạy cảm)."""
    if report_type == "users":
        stats = get_user_statistics(date_from, date_to)
        headers = ["Nhóm chỉ tiêu", "Phân loại", "Số lượng"]
        rows = [["Tổng hợp", "Tổng người dùng trong kỳ", stats["total_users"]]]
        for r in stats["by_role"]:
            rows.append(["Theo vai trò", r["label"], r["count"]])
        for s in stats["by_status"]:
            rows.append(["Theo trạng thái", s["label"], s["count"]])
        return "Thong_ke_nguoi_dung", headers, rows

    stats = get_opportunity_and_application_statistics(date_from, date_to)
    headers = ["Nhóm chỉ tiêu", "Trạng thái", "Số lượng"]
    rows = [
        ["Tin học việc", "TỔNG CỘNG", stats["total_opportunities"]],
    ]
    for o in stats["opportunities_by_status"]:
        rows.append(["Tin học việc", o["status"], o["count"]])
    rows.append(["Hồ sơ ứng tuyển", "TỔNG CỘNG", stats["total_applications"]])
    for a in stats["applications_by_status"]:
        rows.append(["Hồ sơ ứng tuyển", a["status"], a["count"]])
    return "Thong_ke_tin_va_ung_tuyen", headers, rows


def export_statistics_csv(report_type: str, date_from: str | None = None, date_to: str | None = None) -> tuple[str, bytes]:
    filename_prefix, headers, rows = build_report_rows(report_type, date_from, date_to)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    # UTF-8 BOM để mở tiếng Việt chuẩn trên Excel Windows
    content = ("﻿" + buf.getvalue()).encode("utf-8")
    return f"{filename_prefix}.csv", content


def export_statistics_xlsx(report_type: str, date_from: str | None = None, date_to: str | None = None) -> tuple[str, bytes]:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    filename_prefix, headers, rows = build_report_rows(report_type, date_from, date_to)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BaoCaoThongKe"

    ws.append(["BÁO CÁO THỐNG KÊ HỆ THỐNG INTERNDN"])
    ws["A1"].font = Font(size=14, bold=True, color="047857")
    period = f"Từ ngày: {date_from or 'Tất cả'} — Đến ngày: {date_to or 'Hiện tại'}"
    ws.append([period])
    ws["A2"].font = Font(italic=True, color="64748B")
    ws.append([])

    header_row_idx = 4
    ws.append(headers)
    header_fill = PatternFill(start_color="047857", end_color="047857", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row_idx, column=col_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for r in rows:
        ws.append(r)

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 16)

    out = io.BytesIO()
    wb.save(out)
    return f"{filename_prefix}.xlsx", out.getvalue()
