"""Calendar comparison shared by matching and application previews."""
from datetime import date, timedelta
from apps.schedules.intervals import minutes, subtract, intersect, free_intervals


def shift_occurs(weekday, first, last):
    return bool(first and last and (weekday - first.weekday()) % 7 <= (last - first).days)


def weekly_capacity(shifts, first, last):
    """Count distinct configured minutes for weekdays occurring in the job period."""
    by_day = {day: [] for day in range(7)}
    for shift in shifts:
        if shift_occurs(shift["weekday"], first, last):
            by_day[shift["weekday"]].append((shift["start_time"], shift["end_time"]))
    return sum(minutes(slots) for slots in by_day.values())


def has_effective_shift(job):
    if not job.get("start_date") or not job.get("end_date"):
        return False
    first, last = date.fromisoformat(job["start_date"]), date.fromisoformat(job["end_date"])
    return any(
        shift_occurs(s["weekday"], first, last)
        for s in job.get("shifts") or []
    )


def schedule_fit(rows, preference, job, *, conflicts=None, all_offered=False):
    if not job.get("start_date") or not job.get("end_date"):
        return None,False,["Tin chưa khai báo khoảng thời gian học việc."],[]
    first=date.fromisoformat(job["start_date"])
    last=date.fromisoformat(job["end_date"])
    hours=job.get("hours_per_week")
    shifts=job.get("shifts",[])
    reasons=[]
    if shifts and not has_effective_shift(job):
        return None, False, ["Không có ca tiếp nhận nào có hiệu lực trong khoảng thời gian học việc của tin. Doanh nghiệp cần kiểm tra thứ đã chọn và kỳ học việc."], []
    if not shifts or not hours or not 1<=hours<=168 or not 0<=(last-first).days<=366:
        return None,False,["Thiếu dữ liệu lịch hoặc số giờ yêu cầu."],[]
    if not preference:
        preference = dict(available_from=job["start_date"], available_to=job["end_date"],
                          max_hours_per_week=168)
    if preference["available_from"]>first.isoformat() or preference["available_to"]<last.isoformat():
        reasons.append("Khoảng thời gian bạn có thể học việc không bao phủ thời gian tuyển dụng. Kiểm tra mục tiêu học việc.")
    weeks={}
    mandatory_days=set()
    unavailable_days=set()
    insufficient_offered=False
    insufficient_available=False
    capped=False
    weekday_names=('Thứ 2','Thứ 3','Thứ 4','Thứ 5','Thứ 6','Thứ 7','Chủ nhật')
    def weekday_label(days):
        return ', '.join(weekday_names[d] for d in sorted(days))
    blocked = [r for r in rows if r["kind"] in ("STUDY", "BUSY")]
    day=first
    while day<=last:
        key=(day-timedelta(days=day.weekday())).isoformat()
        w=weeks.setdefault(key,dict(week=key,days=0,offered=0,available=0,mandatory=0,missing=0,unavailable_days=set()))
        w["days"]+=1
        # Repeat employer shifts throughout the job period, including legacy rows.
        weekday = day.weekday()
        offered = [(s["start_time"], s["end_time"]) for s in shifts if s["weekday"] == weekday]
        mandatory = [(s["start_time"], s["end_time"]) for s in shifts
                     if s["weekday"] == weekday and s.get("mandatory", True)]
        free = free_intervals([(r["start_time"], r["end_time"]) for r in blocked
                               if r["weekday"] == weekday and r["valid_from"] <= day.isoformat() <= r["valid_to"]])
        if not preference["available_from"]<=day.isoformat()<=preference["available_to"]: free=[]
        w["offered"]+=minutes(offered)
        w["available"]+=minutes(intersect(offered,free))
        w["mandatory"]+=minutes(mandatory)
        gaps = subtract(mandatory, free)
        if conflicts is not None:
            for a, b in gaps:
                conflicts.append(dict(date=day.isoformat(), start=f"{a//60:02}:{a%60:02}", end=f"{b//60:02}:{b%60:02}"))
        missing=minutes(gaps)
        w["missing"]+=missing
        if missing: mandatory_days.add(day.weekday())
        if minutes(subtract(offered,free)): w["unavailable_days"].add(day.weekday())
        day+=timedelta(days=1)
    for w in weeks.values():
        w["required"] = w["offered"] if all_offered else max((hours*60*w["days"]+3)//7, w["mandatory"])
        raw_available=w["available"]
        # Optional shifts cannot replace missed mandatory minutes.
        limit = preference["max_hours_per_week"] * 60
        w["overlap"] = raw_available
        w["missing"] = max(w["missing"], w["mandatory"] - limit)
        w["available"] = min(raw_available, w["required"] - w["missing"], limit)
        w["compatible"] = w["available"]
        if w["offered"]<w["required"]: insufficient_offered=True
        if w["available"]<w["required"]:
            insufficient_available=True
            unavailable_days.update(w["unavailable_days"])
            if preference["max_hours_per_week"]*60<min(raw_available,w["required"]): capped=True
        del w["unavailable_days"]
    if insufficient_offered: reasons.append("Tổng số giờ ca tiếp nhận trong tuần không đủ yêu cầu.")
    if mandatory_days: reasons.append("Xung đột ca bắt buộc: "+weekday_label(mandatory_days)+".")
    if insufficient_available:
        reasons.append("Tổng số giờ phù hợp trong tuần chưa đủ yêu cầu.")
        if unavailable_days: reasons.append("Ca tiếp nhận chưa khớp lịch rảnh: "+weekday_label(unavailable_days)+".")
        if capped: reasons.append("Giới hạn số giờ học việc tối đa mỗi tuần chưa đủ.")
    total=sum(w["required"] for w in weeks.values())
    return (100*sum(w["available"] for w in weeks.values())/total if total else None),bool(total) and not reasons,reasons,list(weeks.values())


def compare(rows, shifts, preference, start, end, hours_per_week=None):
    """Without a weekly target, the standalone comparison measures all offered hours."""
    if end < start or (end-start).days > 366:
        raise ValueError("Khoảng đối chiếu tối đa 367 ngày")
    conflicts = []
    job = dict(start_date=start.isoformat(), end_date=end.isoformat(), shifts=shifts,
               hours_per_week=hours_per_week if hours_per_week is not None else 1)
    score, eligible, reasons, weeks = schedule_fit(
        rows, preference, job, conflicts=conflicts, all_offered=hours_per_week is None,
    )
    return dict(status="READY" if score is not None else "INCOMPLETE", weeks=weeks,
                eligible=eligible, score=round(score, 2) if score is not None else None,
                compatible_hours=round(sum(w["compatible"] for w in weeks)/60, 2),
                conflicts=conflicts, reasons=reasons)
