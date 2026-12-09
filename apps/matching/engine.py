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
        reasons.append("Khoảng thời gian học việc không bao phủ toàn bộ tin.")
    weeks={}
    day=first
    while day<=last:
        key=(day-timedelta(days=day.weekday())).isoformat()
        w=weeks.setdefault(key,dict(week=key,days=0,offered=0,available=0,mandatory=0,missing=0))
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
        w["missing"]+=minutes(subtract(mandatory,free))
        day+=timedelta(days=1)
    for w in weeks.values():
        w["required"]=max((hours*60*w["days"]+3)//7,w["mandatory"])
        w["available"]=min(w["available"],w["required"],preference["max_hours_per_week"]*60)
        if w["offered"]<w["required"]: reasons.append("Ca tiếp nhận không đủ giờ yêu cầu: "+w["week"])
        if w["missing"]: reasons.append("Xung đột ca bắt buộc: "+w["week"])
        if w["available"]<w["required"]: reasons.append("Thiếu giờ phù hợp: "+w["week"])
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
