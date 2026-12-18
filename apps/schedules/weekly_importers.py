"""Weekly import adapter; the standalone demo retains its legacy parser."""
from io import BytesIO
from zipfile import ZipFile
from .importers import parse_upload, minute
from .weekly import normalize_subject, WEEKLY_FROM, WEEKLY_TO

FIELDS = ("subject", "weekday", "start_time", "end_time")

def parse_weekly_upload(upload):
    rows = []
    errors = []
    if upload.name.lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        data = upload.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("File vượt quá 2 MB")
        with ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 20_000_000:
                raise ValueError("Excel giải nén quá lớn")
        wb = load_workbook(BytesIO(data), read_only=True, data_only=True)
        try:
            it = wb.active.iter_rows(values_only=True)
            header = [str(v or "").strip().lower() for v in next(it, ())]
            if any(header.count(k) != 1 for k in FIELDS):
                raise ValueError("Cần các cột: " + ", ".join(FIELDS))
            indices = [header.index(k) for k in FIELDS]
            for i, values in enumerate(it, 2):
                if i > 501:
                    raise ValueError("Tối đa 500 dòng")
                if not any(v is not None for v in values):
                    continue
                try:
                    subject, weekday, start, end = [values[j] for j in indices]
                    if not subject or isinstance(weekday, bool) or float(weekday) != int(weekday):
                        raise ValueError("Tên môn hoặc thứ không hợp lệ")
                    weekday = int(weekday)
                    a, b = minute(start), minute(end)
                    if not 0 <= weekday <= 6 or not 0 <= a < b <= 1440:
                        raise ValueError("Khung giờ không hợp lệ")
                    rows.append(dict(subject=normalize_subject(subject), weekday=weekday, start_time=a, end_time=b))
                except (ValueError, TypeError, IndexError, OverflowError) as e:
                    errors.append(f"Dòng {i}: {e}")
        finally:
            wb.close()
    else:
        rows, errors = parse_upload(upload)
    result = {}
    for r in rows:
        key = (r["weekday"], r["start_time"], r["end_time"])
        name = normalize_subject(r["subject"])
        if key in result and result[key]["subject"] != name:
            errors.append("Hai môn khác nhau cùng khung giờ: " + name)
            continue
        result[key] = dict(subject=name, weekday=key[0], start_time=key[1], end_time=key[2],
                           valid_from=WEEKLY_FROM.isoformat(), valid_to=WEEKLY_TO.isoformat(),
                           start_label=f"{key[1]//60:02}:{key[1]%60:02}",
                           end_label=f"{key[2]//60:02}:{key[2]%60:02}",
                           day_label=("T2","T3","T4","T5","T6","T7","CN")[key[0]])
    return sorted(result.values(), key=lambda r:(r["weekday"], r["start_time"])), errors
