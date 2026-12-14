"""Pure matching service. Inputs are normalized snapshots, not ORM objects."""
from datetime import date,timedelta
from .scoring import skill_score,preference_score,combine
from apps.schedules.intervals import minutes,subtract,intersect

def schedule_fit(rows, preference, job):
    if not job.get("start_date") or not job.get("end_date"):
        return None,False,["Tin chưa khai báo khoảng thời gian học việc."],[]
    first=date.fromisoformat(job["start_date"])
    last=date.fromisoformat(job["end_date"])
    hours=job.get("hours_per_week")
    shifts=job.get("shifts",[])
    reasons=[]
    if not preference or not any(r["kind"]=="FREE" for r in rows) or not shifts or not hours or not 1<=hours<=168 or not 0<=(last-first).days<=366:
        return None,False,["Thiếu dữ liệu lịch hoặc số giờ yêu cầu."],[]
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
    day=first
    while day<=last:
        key=(day-timedelta(days=day.weekday())).isoformat()
        w=weeks.setdefault(key,dict(week=key,days=0,offered=0,available=0,mandatory=0,missing=0,unavailable_days=set()))
        w["days"]+=1
        def spans(items):
            return [(r["start_time"],r["end_time"]) for r in items if r["weekday"]==day.weekday() and r["valid_from"]<=day.isoformat()<=r["valid_to"]]
        offered=spans(shifts)
        mandatory=spans([s for s in shifts if s.get("mandatory")])
        free=subtract(spans([r for r in rows if r["kind"]=="FREE"]),spans([r for r in rows if r["kind"] in ("STUDY","BUSY")]))
        if not preference["available_from"]<=day.isoformat()<=preference["available_to"]: free=[]
        w["offered"]+=minutes(offered)
        w["available"]+=minutes(intersect(offered,free))
        w["mandatory"]+=minutes(mandatory)
        missing=minutes(subtract(mandatory,free))
        w["missing"]+=missing
        if missing: mandatory_days.add(day.weekday())
        if minutes(subtract(offered,free)): w["unavailable_days"].add(day.weekday())
        day+=timedelta(days=1)
    for w in weeks.values():
        w["required"]=max((hours*60*w["days"]+3)//7,w["mandatory"])
        raw_available=w["available"]
        w["available"]=min(raw_available,w["required"],preference["max_hours_per_week"]*60)
        if w["offered"]<w["required"]: insufficient_offered=True
        if w["available"]<w["required"]:
            insufficient_available=True
            unavailable_days.update(w["unavailable_days"])
            if preference["max_hours_per_week"]*60<min(raw_available,w["required"]): capped=True
        del w["unavailable_days"]
    if insufficient_offered: reasons.append("Tổng số giờ ca tiếp nhận trong tuần không đủ yêu cầu.")
    if insufficient_offered and not any(w["offered"] for w in weeks.values()):
        reasons.append("Không có ca tiếp nhận nào có hiệu lực trong khoảng thời gian học việc của tin.")
    if insufficient_offered:
        configured_days={r["weekday"] for r in shifts}
        if configured_days: reasons.append("Các thứ doanh nghiệp đã khai báo ca: "+weekday_label(configured_days)+".")
    if mandatory_days: reasons.append("Xung đột ca bắt buộc: "+weekday_label(mandatory_days)+".")
    if insufficient_available:
        reasons.append("Tổng số giờ phù hợp trong tuần chưa đủ yêu cầu.")
        if unavailable_days: reasons.append("Ca tiếp nhận chưa khớp lịch rảnh: "+weekday_label(unavailable_days)+".")
        if capped: reasons.append("Giới hạn số giờ học việc tối đa mỗi tuần chưa đủ.")
    total=sum(w["required"] for w in weeks.values())
    return (100*sum(w["available"] for w in weeks.values())/total if total else None),not reasons,reasons,list(weeks.values())

def calculate_match(profile,rows,preference,job,today):
    levels=profile.get("levels",{})
    req=job.get("requirements",[])
    skill=skill_score(levels,req)
    schedule,eligible,reasons,weeks=schedule_fit(rows,preference,job)
    preferences=profile.get("preferences",[])
    pref=preference_score(preferences,job)
    if skill is None: reasons.append("Chưa khai báo kỹ năng.")
    if pref is None: reasons.append("Chưa khai báo nguyện vọng.")
    public=job.get("status")=="PUBLISHED" and (job.get("deadline") or "")>=today.isoformat() and (job.get("end_date") or "")>=today.isoformat()
    if not public: reasons.append("Tin không còn công khai hợp lệ.")
    warnings=["Kỹ năng bắt buộc chưa đạt: "+str(k) for k,m,r in req if r and levels.get(k,0)<m]
    result=combine(skill,schedule,pref,eligible and public)
    result.update(skill_score=skill,schedule_score=schedule,preference_score=pref,reasons=reasons,warnings=warnings,weekly_breakdown=weeks,algorithm_version="v1")
    return result

def recommend_opportunities(profile,rows,preference,jobs,feedback,today):
    out=[]
    for job in jobs:
        result=calculate_match(profile,rows,preference,job,today)
        if result["eligible"] and result["total_score"] is not None and result["total_score"]>=60 and feedback.get(str(job["id"]))!="SKIPPED":
            out.append(dict(job=job,match=result,feedback=feedback.get(str(job["id"]),"")))
    out.sort(key=lambda x:x["job"]["id"])
    out.sort(key=lambda x:x["job"]["published_at"],reverse=True)
    out.sort(key=lambda x:x["match"]["total_score"],reverse=True)
    return out
