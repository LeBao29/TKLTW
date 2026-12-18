"""Khoảng thời gian thống kê. Mọi mốc ngày được hiểu theo giờ Việt Nam (Asia/Ho_Chi_Minh), DB lưu UTC.

Khoảng lọc là [từ ngày 00:00, đến ngày + 1 ngày 00:00) theo giờ VN: ngày cuối được tính trọn vẹn.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone

VN = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_RANGE_DAYS = 731  # giới hạn truy vấn: tối đa 2 năm
MAX_DAILY_DAYS = 366
GRANULARITIES = (("day", "Theo ngày"), ("week", "Theo tuần"), ("month", "Theo tháng"))


def today_vn() -> date:
    return timezone.now().astimezone(VN).date()


@dataclass(frozen=True)
class DateRange:
    start: date  # bao gồm
    end: date  # bao gồm

    @property
    def start_dt(self) -> datetime:
        return datetime.combine(self.start, time.min, tzinfo=VN)

    @property
    def end_dt(self) -> datetime:  # loại trừ
        return datetime.combine(self.end + timedelta(days=1), time.min, tzinfo=VN)

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def label(self) -> str:
        return f"{self.start:%d/%m/%Y} – {self.end:%d/%m/%Y}"

    def within(self, field: str) -> dict:
        """Điều kiện lọc queryset: ``qs.filter(**rng.within("created_at"))``."""
        return {f"{field}__gte": self.start_dt, f"{field}__lt": self.end_dt}


def default_range() -> DateRange:
    end = today_vn()
    return DateRange(end - timedelta(days=29), end)


def auto_granularity(rng: DateRange) -> str:
    if rng.days <= 62:
        return "day"
    return "week" if rng.days <= MAX_DAILY_DAYS else "month"


def bucket_expr(field: str, granularity: str):
    """Hàm gom nhóm theo ngày/tuần(thứ Hai)/tháng, cắt theo giờ VN (không theo UTC)."""
    return {"day": TruncDate, "week": TruncWeek, "month": TruncMonth}[granularity](field, tzinfo=VN)


def normalize_bucket(value, granularity: str) -> date:
    if isinstance(value, datetime):
        value = value.astimezone(VN).date()
    return value


def bucket_start(day: date, granularity: str) -> date:
    if granularity == "week":
        return day - timedelta(days=day.weekday())
    if granularity == "month":
        return day.replace(day=1)
    return day


def bucket_starts(rng: DateRange, granularity: str) -> list:
    """Danh sách đầu kỳ liên tục (kể cả kỳ không có dữ liệu) để biểu đồ/bảng không bị đứt đoạn."""
    result, current = [], bucket_start(rng.start, granularity)
    while current <= rng.end:
        result.append(current)
        if granularity == "day":
            current += timedelta(days=1)
        elif granularity == "week":
            current += timedelta(days=7)
        else:
            current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
    return result


def bucket_label(day: date, granularity: str) -> str:
    if granularity == "week":
        return f"Tuần từ {day:%d/%m/%Y}"
    if granularity == "month":
        return f"Tháng {day:%m/%Y}"
    return f"{day:%d/%m/%Y}"
