"""Weekly student calendar policy; employer shifts retain actual validity dates."""
import re
from datetime import date

WEEKLY_FROM = date.min
WEEKLY_TO = date.max

def normalize_subject(value):
    lines = []
    for line in str(value or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if re.match(r"(?i)^(?:phòng(?: học)?|room|mã học phần|mã lớp|course code)\s*[:：]", line):
            continue
        line = re.split(r"(?i)\s*(?:[;|,]\s*|\s+)(?:phòng(?: học)?|room|mã học phần|mã lớp|course code)\s*[:：]", line, maxsplit=1)[0].strip()
        if re.fullmatch(r"(?:\d{5,}|\d{2,}[-.]\d{2,})(?:\s*[-–]\s*[\d.-]+)*", line):
            continue
        if re.fullmatch(r"[A-Z]\d{1,3}[-.]\d{2,}[A-Z]?", line):
            continue
        line = re.sub(r"^\d{5,}(?:\s*[-–]\s*\d{2,}-\d{2,})?\s*[-–:]\s*", "", line).strip()
        if line:
            lines.append(line)
    return " ".join(lines)[:150] or "Buổi học"

def slot_key(obj):
    return (obj.weekday, obj.start_time, obj.end_time, getattr(obj, "kind", None))

def unique_weekly(rows):
    seen = set()
    for obj in rows:
        key = slot_key(obj)
        if key not in seen:
            seen.add(key)
            yield obj
