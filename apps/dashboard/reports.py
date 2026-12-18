"""Tổng hợp số liệu (MD091, MD092) và xuất tệp (MD093) từ MỘT nguồn: trang web và tệp xuất luôn khớp nhau.

Nguyên tắc: chỉ số liệu tổng hợp, không có email/SĐT/tên cá nhân; truy vấn đọc, không ghi; model của app khác
(students, companies, applications) được truy cập tùy chọn — app chưa cài thì phần đó ghi chú "chưa khả dụng".
"""
import csv
import io
import re
from dataclasses import dataclass, field

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldError
from django.db.models import Count

from apps.accounts.models import UserRole, UserStatus

from . import periods

ROLE_LABELS = {UserRole.STUDENT: "Sinh viên", UserRole.EMPLOYER: "Doanh nghiệp", UserRole.ADMIN: "Quản trị viên"}
ACCOUNT_STATUS_LABELS = {UserStatus.PENDING: "Chờ xác thực", UserStatus.ACTIVE: "Đang hoạt động", UserStatus.LOCKED: "Bị khóa"}
COMPANY_STATUS_LABELS = {"PENDING": "Chờ xác thực", "VERIFIED": "Đã xác thực", "REJECTED": "Bị từ chối"}
OPPORTUNITY_STATUS_LABELS = {
    "DRAFT": "Bản nháp", "PENDING": "Chờ duyệt", "PUBLISHED": "Đang đăng", "REJECTED": "Bị từ chối",
    "PAUSED": "Tạm dừng", "CLOSED": "Đã đóng", "EXPIRED": "Hết hạn", "REMOVED": "Đã gỡ",
}
APPLICATION_STATUS_LABELS = {
    "SUBMITTED": "Đã nộp", "REVIEWING": "Đang xét", "INTERVIEW": "Phỏng vấn", "OFFERED": "Đã nhận đề nghị",
    "ACCEPTED": "Đã chấp nhận", "IN_PROGRESS": "Đang học việc", "COMPLETED": "Hoàn thành",
    "REJECTED": "Bị từ chối", "WITHDRAWN": "Đã rút", "CANCELLED": "Đã hủy",
}
OFFER_REACHED = ("OFFERED", "ACCEPTED", "IN_PROGRESS", "COMPLETED")
MODERATION_OUTCOME_LABELS = {
    "APPROVED": "Đã duyệt", "REJECTED": "Từ chối", "CLEAR": "Không vi phạm", "WARNED": "Cảnh cáo", "REMOVED": "Đã gỡ",
}
MAX_EXPORT_ROWS = 20000


@dataclass
class Table:
    key: str
    title: str
    headers: list
    rows: list
    note: str = ""
    bar_column: int | None = None  # chỉ số cột số để vẽ thanh tỷ lệ trên trang web

    def bars(self):
        if self.bar_column is None or not self.rows:
            return None
        top = max((r[self.bar_column] for r in self.rows if isinstance(r[self.bar_column], int)), default=0)
        return [round(100 * r[self.bar_column] / top) if top and isinstance(r[self.bar_column], int) else 0 for r in self.rows]

    def display_rows(self):
        bars = self.bars()
        return [(row, bars[i] if bars else None) for i, row in enumerate(self.rows)]


@dataclass
class Report:
    slug: str
    title: str
    period: periods.DateRange
    granularity: str
    tables: list = field(default_factory=list)
    has_period_data: bool = False

    def row_count(self) -> int:
        return sum(len(t.rows) for t in self.tables)


def optional_model(app_label, name):
    try:
        return apps.get_model(app_label, name)
    except LookupError:
        return None


def _pct(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "—"


def _series(rng, granularity, columns: dict):
    """columns: {tên cột: {đầu kỳ: số}} → hàng liên tục từ đầu đến cuối khoảng."""
    rows = []
    for start in periods.bucket_starts(rng, granularity):
        values = [col.get(start, 0) for col in columns.values()]
        rows.append([periods.bucket_label(start, granularity), *values])
    return rows


def _count_by_bucket(qs, field_name, granularity, group_field=None):
    """Đếm theo kỳ (và tùy chọn theo một trường phân nhóm). Trả {nhóm: {kỳ: n}} hoặc {kỳ: n}."""
    annotated = qs.annotate(_b=periods.bucket_expr(field_name, granularity))
    if group_field is None:
        return {periods.normalize_bucket(b, granularity): n
                for b, n in annotated.values_list("_b").annotate(n=Count("pk")) if b is not None}
    result = {}
    for b, group, n in annotated.values_list("_b", group_field).annotate(n=Count("pk")):
        if b is not None:
            result.setdefault(group, {})[periods.normalize_bucket(b, granularity)] = n
    return result


# ------------------------------------------------------------------------ MD091
def build_users_report(rng: periods.DateRange, granularity: str) -> Report:
    User = get_user_model()
    report = Report("users", "Thống kê người dùng", rng, granularity)
    registered = User.objects.filter(**rng.within("created_at")).exclude(role=UserRole.ADMIN)
    by_role = dict(registered.values_list("role").annotate(n=Count("pk")))
    verified = User.objects.filter(**rng.within("verified_at")).exclude(role=UserRole.ADMIN).count()
    logged_in = User.objects.filter(**rng.within("last_login")).exclude(role=UserRole.ADMIN).values("pk").distinct().count()

    kpi = [
        ["Tài khoản đăng ký mới", sum(by_role.values())],
        ["Sinh viên đăng ký mới", by_role.get(UserRole.STUDENT, 0)],
        ["Doanh nghiệp đăng ký mới", by_role.get(UserRole.EMPLOYER, 0)],
        ["Tài khoản được xác thực trong kỳ", verified],
        ["Người dùng có đăng nhập lần cuối trong kỳ (không trùng)", logged_in],
    ]
    locked = None
    audit = optional_model("moderation", "AuditLog")
    if audit is not None:
        locked = audit.objects.filter(action="account_locked", target_type="accounts.User", **rng.within("created_at")) \
            .exclude(target_id=None).values("target_id").distinct().count()
        kpi.append(["Tài khoản bị khóa trong kỳ (không trùng)", locked])
    report.has_period_data = any(v for _, v in kpi)
    report.tables.append(Table("overview", f"Tổng quan trong kỳ ({rng.label()})", ["Chỉ số", "Số lượng"], kpi))

    matrix = {(r, s): n for r, s, n in User.objects.values_list("role", "status").annotate(n=Count("pk"))}
    snapshot = []
    for role in (UserRole.STUDENT, UserRole.EMPLOYER, UserRole.ADMIN):
        counts = [matrix.get((role, s), 0) for s in ACCOUNT_STATUS_LABELS]
        snapshot.append([ROLE_LABELS[role], *counts, sum(counts)])
    report.tables.append(Table(
        "accounts_now", "Tài khoản theo vai trò và trạng thái (hiện tại)",
        ["Vai trò", *ACCOUNT_STATUS_LABELS.values(), "Tổng"], snapshot,
        note="Số liệu tại thời điểm xem, không phụ thuộc khoảng thời gian.",
    ))

    series = _count_by_bucket(registered, "created_at", granularity, group_field="role")
    students, employers = series.get(UserRole.STUDENT, {}), series.get(UserRole.EMPLOYER, {})
    total = {b: students.get(b, 0) + employers.get(b, 0) for b in set(students) | set(employers)}
    unit = {"day": "ngày", "week": "tuần", "month": "tháng"}[granularity]
    report.tables.append(Table(
        "registrations", f"Đăng ký mới theo {unit}", ["Thời gian", "Sinh viên", "Doanh nghiệp", "Tổng"],
        _series(rng, granularity, {"s": students, "e": employers, "t": total}), bar_column=3,
    ))

    profile = optional_model("students", "StudentProfile")
    if profile is not None:
        try:
            years = {y: n for y, n in profile.objects.values_list("year").annotate(n=Count("pk"))}
        except FieldError:
            years = None
        if years is not None:
            rows = [[f"Năm {y}" if y else "Chưa khai báo", n] for y, n in sorted(years.items(), key=lambda kv: (kv[0] is None, kv[0] or 0))]
            report.tables.append(Table("students_by_year", "Hồ sơ sinh viên theo năm học (hiện tại)", ["Năm học", "Số hồ sơ"], rows, bar_column=1))
    company = optional_model("companies", "CompanyProfile")
    if company is not None:
        counts = dict(company.objects.values_list("status").annotate(n=Count("pk")))
        rows = [[label, counts.get(code, 0)] for code, label in COMPANY_STATUS_LABELS.items()]
        report.tables.append(Table("companies_by_status", "Doanh nghiệp theo trạng thái xác thực (hiện tại)", ["Trạng thái", "Số doanh nghiệp"], rows, bar_column=1))
    return report


# ------------------------------------------------------------------------ MD092
def build_opportunities_report(rng: periods.DateRange, granularity: str) -> Report:
    from apps.moderation import opportunity_services as opp_svc
    from apps.moderation.models import ModerationRecord

    Opp = opp_svc.opportunity_model()
    report = Report("opportunities", "Thống kê tin học việc", rng, granularity)
    created = Opp.objects.filter(**rng.within("created_at"))
    published_in = Opp.objects.filter(**rng.within("published_at"))
    kpi = [
        ["Tin tạo mới trong kỳ", created.count()],
        ["Tin được duyệt công khai trong kỳ", published_in.count()],
        ["Doanh nghiệp có tin mới trong kỳ (không trùng)", created.values("company").distinct().count()],
        ["Tin đang công khai hiện tại (còn hạn, doanh nghiệp đã xác thực)", opp_svc.public_queryset(today=periods.today_vn()).count()],
        ["Tin đang chờ duyệt hiện tại", Opp.objects.filter(status="PENDING").count()],
    ]
    report.has_period_data = any(v for label, v in kpi[:3])
    report.tables.append(Table("overview", f"Tổng quan trong kỳ ({rng.label()})", ["Chỉ số", "Số lượng"], kpi))

    by_status = opp_svc.status_counts(created, today=periods.today_vn())
    rows = [[label, by_status.get(code, 0)] for code, label in OPPORTUNITY_STATUS_LABELS.items()]
    other = sum(n for code, n in by_status.items() if code not in OPPORTUNITY_STATUS_LABELS)
    if other:
        rows.append(["Khác", other])
    report.tables.append(Table("by_status", "Tin tạo trong kỳ theo trạng thái hiện tại", ["Trạng thái", "Số tin"], rows, bar_column=1))

    by_mode = sorted(created.values_list("mode").annotate(n=Count("pk")), key=lambda kv: (-kv[1], kv[0] or ""))
    report.tables.append(Table("by_mode", "Tin tạo trong kỳ theo hình thức", ["Hình thức", "Số tin"],
                               [[mode or "Chưa khai báo", n] for mode, n in by_mode], bar_column=1))

    unit = {"day": "ngày", "week": "tuần", "month": "tháng"}[granularity]
    report.tables.append(Table(
        "series", f"Tin mới và tin được duyệt theo {unit}", ["Thời gian", "Tin tạo mới", "Tin được duyệt"],
        _series(rng, granularity, {
            "c": _count_by_bucket(created, "created_at", granularity),
            "p": _count_by_bucket(published_in, "published_at", granularity),
        }), bar_column=1,
    ))
    outcomes = dict(ModerationRecord.objects.filter(**rng.within("created_at")).values_list("outcome").annotate(n=Count("pk")))
    report.tables.append(Table(
        "moderation", "Kết quả kiểm duyệt trong kỳ", ["Kết quả", "Số lượt"],
        [[label, outcomes.get(code, 0)] for code, label in MODERATION_OUTCOME_LABELS.items()], bar_column=1,
    ))
    return report


def build_applications_report(rng: periods.DateRange, granularity: str) -> Report:
    report = Report("applications", "Thống kê hồ sơ ứng tuyển", rng, granularity)
    Application = optional_model("applications", "Application")
    if Application is None:
        report.tables.append(Table("unavailable", "Hồ sơ ứng tuyển", ["Thông báo"], [["Module hồ sơ ứng tuyển chưa khả dụng."]]))
        return report
    History = optional_model("applications", "ApplicationHistory")
    submitted = Application.objects.filter(**rng.within("submitted_at"))
    total = submitted.count()
    by_status = dict(submitted.values_list("status").annotate(n=Count("pk")))
    ids = submitted.values("pk")
    if History is not None:  # đếm theo lịch sử: đơn từng đi qua mốc, kể cả khi sau đó bị rút/từ chối
        interviewed = History.objects.filter(application__in=ids, to_status="INTERVIEW").values("application").distinct().count()
        offered = History.objects.filter(application__in=ids, to_status__in=OFFER_REACHED).values("application").distinct().count()
        basis = "Tính theo lịch sử chuyển trạng thái."
    else:
        interviewed = submitted.filter(status__in=("INTERVIEW", *OFFER_REACHED)).count()
        offered = submitted.filter(status__in=OFFER_REACHED).count()
        basis = "Tính theo trạng thái hiện tại (chưa có lịch sử chuyển trạng thái)."
    kpi = [
        ["Hồ sơ nộp trong kỳ", total],
        ["Sinh viên ứng tuyển (không trùng)", submitted.values("student").distinct().count()],
        ["Tin có hồ sơ (không trùng)", submitted.values("opportunity").distinct().count()],
        ["Hồ sơ từng được mời phỏng vấn", interviewed],
        ["Hồ sơ từng nhận đề nghị", offered],
        ["Tỷ lệ nhận đề nghị", _pct(offered, total)],
    ]
    report.has_period_data = total > 0
    report.tables.append(Table("overview", f"Tổng quan trong kỳ ({rng.label()})", ["Chỉ số", "Giá trị"], kpi, note=basis))
    rows = [[label, by_status.get(code, 0)] for code, label in APPLICATION_STATUS_LABELS.items()]
    other = sum(n for code, n in by_status.items() if code not in APPLICATION_STATUS_LABELS)
    if other:
        rows.append(["Khác", other])
    report.tables.append(Table("by_status", "Hồ sơ nộp trong kỳ theo trạng thái hiện tại", ["Trạng thái", "Số hồ sơ"], rows, bar_column=1))
    unit = {"day": "ngày", "week": "tuần", "month": "tháng"}[granularity]
    report.tables.append(Table(
        "series", f"Hồ sơ nộp theo {unit}", ["Thời gian", "Hồ sơ nộp"],
        _series(rng, granularity, {"n": _count_by_bucket(submitted, "submitted_at", granularity)}), bar_column=1,
    ))
    return report


def build_trends_report(rng: periods.DateRange, granularity: str) -> Report:
    """Activity dates, not current application status; distinct students per bucket."""
    from apps.applications.models import Application, ApplicationHistory, ApplicationStatus
    from apps.moderation.models import Report as ViolationReport

    submitted = Application.objects.filter(**rng.within("submitted_at"))
    accepted = ApplicationHistory.objects.filter(
        to_status=ApplicationStatus.ACCEPTED, **rng.within("created_at")
    )
    violations = ViolationReport.objects.filter(**rng.within("created_at"))

    def distinct_series(qs, date_field, student_field):
        return {
            periods.normalize_bucket(bucket, granularity): count
            for bucket, count in qs.order_by().annotate(
                _b=periods.bucket_expr(date_field, granularity)
            ).values_list("_b").annotate(n=Count(student_field, distinct=True))
        }

    counts = [
        submitted.values("student_id").distinct().count(),
        accepted.values("application__student_id").distinct().count(),
        violations.count(),
    ]
    labels = ["Sinh viên đã ứng tuyển", "Sinh viên được chấp nhận", "Báo cáo vi phạm"]
    rows = _series(rng, granularity, {
        "submitted": distinct_series(submitted, "submitted_at", "student_id"),
        "accepted": distinct_series(accepted, "created_at", "application__student_id"),
        "reports": _count_by_bucket(violations.order_by(), "created_at", granularity),
    })
    note = ("Sinh viên được đếm không trùng trong từng kỳ; tổng cả khoảng thời gian cũng đếm không trùng. "
            "Chấp nhận tính theo ngày chuyển sang ACCEPTED trong lịch sử đơn; báo cáo tính theo ngày gửi, "
            "bao gồm mọi trạng thái xử lý.")
    return Report("trends", "Xu hướng học việc và báo cáo", rng, granularity,
                  tables=[Table("overview", "Tổng trong khoảng thời gian", ["Chỉ số", "Số lượng"],
                                list(zip(labels, counts))),
                          Table("trends", "Diễn biến theo thời gian", ["Thời gian", *labels], rows, note=note)],
                  has_period_data=any(counts))


BUILDERS = {"trends": build_trends_report, "users": build_users_report, "opportunities": build_opportunities_report, "applications": build_applications_report}
TITLES = {"trends": "Xu hướng", "users": "Người dùng", "opportunities": "Tin học việc", "applications": "Hồ sơ ứng tuyển"}


def build_report(slug, rng, granularity) -> Report:
    return BUILDERS[slug](rng, granularity)


# ------------------------------------------------------------------------ MD093
class ExportError(Exception):
    pass


def safe_cell(value):
    """Chống CSV/Excel formula injection: ô văn bản bắt đầu bằng = + - @ (hoặc tab/CR) bị vô hiệu hóa."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def filename_for(report: Report, fmt: str) -> str:
    return f"interndn-{report.slug}-{report.period.start:%Y%m%d}_{report.period.end:%Y%m%d}.{fmt}"


def export_csv(report: Report) -> bytes:
    """CSV UTF-8 có BOM để Excel đọc đúng tiếng Việt; mỗi bảng cách nhau một dòng trống."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([safe_cell(report.title)])
    writer.writerow(["Khoảng thời gian", report.period.label(), "Múi giờ", "Asia/Ho_Chi_Minh"])
    for table in report.tables:
        writer.writerow([])
        writer.writerow([safe_cell(table.title)])
        if table.note:
            writer.writerow([safe_cell(table.note)])
        writer.writerow([safe_cell(h) for h in table.headers])
        for row in table.rows:
            writer.writerow([safe_cell(c) for c in row])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


_SHEET_BAD = re.compile(r"[\\/*?:\[\]]")


def export_xlsx(report: Report) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    wb.remove(wb.active)
    used = set()
    for index, table in enumerate(report.tables, start=1):
        name = _SHEET_BAD.sub(" ", f"{index}. {table.title}")[:31].strip()
        while name in used:
            name = f"{name[:28]}~{index}"
        used.add(name)
        ws = wb.create_sheet(name)
        ws.append([safe_cell(report.title)])
        ws.append([safe_cell(f"Khoảng thời gian: {report.period.label()} (Asia/Ho_Chi_Minh)")])
        if table.note:
            ws.append([safe_cell(table.note)])
        header_row = ws.max_row + 1
        ws.append([safe_cell(h) for h in table.headers])
        for cell in ws[header_row]:
            cell.font = Font(bold=True)
        for row in table.rows:
            ws.append([safe_cell(c) for c in row])
        ws["A1"].font = Font(bold=True, size=13)
        for column in ws.columns:
            width = max(len(str(c.value)) for c in column if c.value is not None) if any(c.value is not None for c in column) else 8
            ws.column_dimensions[column[0].column_letter].width = min(max(width + 2, 10), 60)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


EXPORTERS = {
    "csv": (export_csv, "text/csv; charset=utf-8"),
    "xlsx": (export_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
}


def export_report(report: Report, fmt: str):
    """Kiểm tra trước khi xuất (IPO): định dạng hợp lệ, có dữ liệu trong kỳ, không vượt giới hạn dòng."""
    if fmt not in EXPORTERS:
        raise ExportError("Định dạng xuất không được hỗ trợ (chỉ CSV hoặc XLSX).")
    if not report.has_period_data:
        raise ExportError("Không có dữ liệu trong khoảng thời gian đã chọn để xuất.")
    if report.row_count() > MAX_EXPORT_ROWS:
        raise ExportError("Báo cáo quá lớn, hãy thu hẹp khoảng thời gian hoặc chọn nhóm theo tuần/tháng.")
    exporter, content_type = EXPORTERS[fmt]
    return exporter(report), content_type, filename_for(report, fmt)
