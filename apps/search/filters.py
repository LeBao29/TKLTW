"""Shared, side-effect-free search filter helpers."""
from datetime import date
from urllib.parse import urlencode

FILTER_KEYS = ("q", "location", "mode", "skill", "field", "position", "schedule", "date_from", "date_to", "favorites")


def filter_values(params):
    return {key: params.get(key, "").strip() for key in FILTER_KEYS if params.get(key, "").strip()}


def filter_query(params, **overrides):
    values = filter_values(params)
    values.update(overrides)
    return urlencode({key: value for key, value in values.items() if value})


def parse_period(date_from, date_to):
    try:
        start = date.fromisoformat(date_from) if date_from else None
        end = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        return None, None, "Ngày không hợp lệ. Vui lòng chọn lại khoảng thời gian."
    if start and end and start > end:
        return None, None, "Ngày bắt đầu không được sau ngày kết thúc."
    return start, end, ""


def overlaps_period(item, start, end):
    """Include jobs overlapping the selected period; unknown dates aren't assumed."""
    if not (start or end):
        return True
    job_start, job_end = item["start_date"], item["end_date"]
    if not (job_start and job_end):
        return False
    return (not start or job_end >= start) and (not end or job_start <= end)
