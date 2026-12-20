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
    if not shifts or not hours or not 0<hours<=168 or not 0<=(last-first).days<=366:
        return None,False,["Thiếu dữ liệu lịch hoặc số giờ yêu cầu."],[]
    # The schedule score uses the actual recurring timetable only.
    # Optional work-goal dates/hours are advisory, not busy intervals.
    weeks={}
    # Group by weekday so a partial final week cannot give a weekday extra weight.
    mandatory_days=set()
    unavailable_days=set()
    insufficient_offered=False
    insufficient_available=False
    weekday_names=('Thứ 2','Thứ 3','Thứ 4','Thứ 5','Thứ 6','Thứ 7','Chủ nhật')
    def weekday_label(days):
        return ', '.join(weekday_names[d] for d in sorted(days))
    blocked = [r for r in rows if r["kind"] in ("STUDY", "BUSY")]
    day=first
    while day<=last:
        key=(day-timedelta(days=day.weekday())).isoformat()
        w=weeks.setdefault(key,dict(week=key,days=0,offered=0,available=0,mandatory=0,missing=0,calendar_overlap=0,calendar_missing=0,daily=[]))
        w["days"]+=1
        # Repeat employer shifts throughout the job period, including legacy rows.
        weekday = day.weekday()
        offered = [(s["start_time"], s["end_time"]) for s in shifts if s["weekday"] == weekday]
        mandatory = [(s["start_time"], s["end_time"]) for s in shifts
                     if s["weekday"] == weekday and s.get("mandatory", True)]
        free = free_intervals([(r["start_time"], r["end_time"]) for r in blocked
                               if r["weekday"] == weekday and r["valid_from"] <= day.isoformat() <= r["valid_to"]])
        # The timetable and the optional work-goal limits are separate.
        # Only actual study/busy intervals can generate calendar conflicts.
        calendar_gaps = subtract(mandatory, free)
        calendar_overlap = minutes(intersect(offered, free))
        w["calendar_overlap"] += calendar_overlap
        w["calendar_missing"] += minutes(calendar_gaps)
        if calendar_gaps:
            mandatory_days.add(weekday)
        if minutes(subtract(offered, free)):
            unavailable_days.add(weekday)
        if conflicts is not None:
            for a, b in calendar_gaps:
                conflicts.append(dict(date=day.isoformat(), start=f"{a//60:02}:{a%60:02}", end=f"{b//60:02}:{b%60:02}"))

        offered_minutes = minutes(offered)
        if offered_minutes:
            w["daily"].append(dict(weekday=weekday, offered=offered_minutes, overlap=calendar_overlap,
                                   mandatory=minutes(mandatory), missing=minutes(calendar_gaps)))
        w["offered"] += offered_minutes
        w["available"] += calendar_overlap
        w["mandatory"] += minutes(mandatory)
        w["missing"] += minutes(calendar_gaps)
        day+=timedelta(days=1)
    for w in weeks.values():
        w["required"] = w["offered"] if all_offered else max((round(hours*60)*w["days"]+3)//7, w["mandatory"])
        raw_available=w["available"]
        # Duration is a separate metric; retain actual overlapping minutes.
        w["overlap"] = raw_available
        w["available"] = min(raw_available, w["required"])
        w["compatible"] = w["available"]
        if w["offered"]<w["required"]: insufficient_offered=True
        if w["available"]<w["required"]:
            insufficient_available=True
    if insufficient_offered: reasons.append("Tổng số giờ ca tiếp nhận trong tuần không đủ yêu cầu.")
    if mandatory_days:
        reasons.append("Xung đột ca bắt buộc: "+weekday_label(mandatory_days)+".")
        reasons.append("Không đáp ứng đầy đủ ít nhất một ca bắt buộc: toàn bộ điểm lịch bằng 0%.")
    if insufficient_available:
        reasons.append("Tổng số giờ phù hợp trong tuần chưa đủ yêu cầu.")
    if unavailable_days:
        reasons.append("Ca tiếp nhận chưa khớp lịch rảnh: "+weekday_label(unavailable_days)+".")
    week_list = list(weeks.values())
    daily = weekday_breakdown(week_list)
    if not daily:
        return None, False, reasons, week_list
    score = 0.0 if mandatory_days else sum(d["score"] for d in daily) / len(daily)
    # Schedule compatibility concerns the offered shifts, not employer capacity.
    return score, score > 0 and not mandatory_days, reasons, week_list


def weekday_breakdown(weeks):
    """Equal weight per configured weekday; overlapping shifts are counted once."""
    names = ("Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật")
    totals = {}
    for week in weeks:
        for day in week["daily"]:
            value = totals.setdefault(day["weekday"], dict(offered=0, overlap=0, mandatory=0, missing=0, count=0))
            for field in ("offered", "overlap", "mandatory", "missing"):
                value[field] += day[field]
            value["count"] += 1
    return [
        dict(weekday=weekday, label=names[weekday],
             offered_minutes=value["offered"] / value["count"],
             free_minutes=value["overlap"] / value["count"],
             mandatory=bool(value["mandatory"]), mandatory_conflict=bool(value["missing"]),
             score=0.0 if value["missing"] else 100 * value["overlap"] / value["offered"])
        for weekday, value in sorted(totals.items())
    ]



def work_goal_warnings(preference, job):
    """Explain old optional goals without changing timetable score/eligibility."""
    if not preference:
        return []
    warnings = []
    start, end = job.get("start_date"), job.get("end_date")
    if start and end and (preference["available_from"] > start or preference["available_to"] < end):
        warnings.append("Khoảng ngày học việc trong mục tiêu chưa bao phủ kỳ học việc của tin (chỉ tham khảo, không trừ điểm lịch).")
    if job.get("hours_per_week") and preference["max_hours_per_week"] < job["hours_per_week"]:
        warnings.append("Số giờ tối đa trong mục tiêu thấp hơn yêu cầu của tin (chỉ tham khảo, không trừ điểm lịch).")
    return warnings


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
                daily_breakdown=weekday_breakdown(weeks), conflicts=conflicts, reasons=reasons, goal_warnings=work_goal_warnings(preference, job))
