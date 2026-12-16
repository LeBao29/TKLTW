"""Pure matching service for normalized profile and opportunity snapshots."""
from apps.schedules.comparison import schedule_fit, has_effective_shift, work_goal_warnings, weekly_capacity, weekday_breakdown
from .scoring import skill_score, preference_score, combine


def calculate_match(profile,rows,preference,job,today):
    levels=profile.get("levels",{})
    req=job.get("requirements",[])
    skill=skill_score(levels,req)
    schedule,eligible,reasons,weeks=schedule_fit(rows,preference,job)
    preferences=profile.get("preferences",[])
    pref=preference_score(preferences,job)
    if req and skill is None: reasons.append("Chưa khai báo kỹ năng.")
    if pref is None: reasons.append("Chưa khai báo nguyện vọng.")
    public=job.get("status")=="PUBLISHED" and (job.get("deadline") or "")>=today.isoformat() and (job.get("end_date") or "")>=today.isoformat()
    if not public: reasons.append("Tin không còn công khai hợp lệ.")
    warnings=["Kỹ năng bắt buộc chưa đạt: "+str(k) for k,m,r in req if r and levels.get(k,0)<m]
    result = combine(
        skill, schedule, pref, eligible and public,
        missing_required=bool(warnings), has_requirements=bool(req),
        mandatory_conflict=any(w["missing"] for w in weeks),
        no_overlap=not any(w["overlap"] for w in weeks),
    )
    result["employer_schedule_missing"] = schedule is None and not has_effective_shift(job)
    # Keep the estimate separate from ranking, eligibility and the full score.
    result["provisional_score"] = None
    if result["employer_schedule_missing"] and pref is not None:
        if not req:
            result["provisional_score"] = round(pref, 1)
        elif skill is not None:
            result["provisional_score"] = round((40 * skill + 20 * pref) / 60, 1)
    result["schedule_compatible"] = eligible
    result["mandatory_conflict"] = any(w["missing"] for w in weeks)
    result["daily_breakdown"] = weekday_breakdown(weeks)
    result["has_requirements"] = bool(req)
    result["matched_hours"] = round(sum(w["available"] for w in weeks) / 60, 1)
    result["required_hours"] = round(sum(w["required"] for w in weeks) / 60, 1)
    result["timetable_hours"] = round(sum(w.get("calendar_overlap", 0) for w in weeks) / 60, 1)
    total_required = sum(w["required"] for w in weeks)
    result["duration_score"] = round(100 * sum(w["available"] for w in weeks) / total_required, 1) if total_required else None
    if result["cap_reason"]:
        reasons.append(result["cap_reason"])
    result["goal_warnings"] = work_goal_warnings(preference, job)
    result["weekly_offered_hours"] = None
    if job.get("start_date") and job.get("end_date"):
        from datetime import date
        result["weekly_offered_hours"] = round(weekly_capacity(job.get("shifts", []),
            date.fromisoformat(job["start_date"]), date.fromisoformat(job["end_date"])) / 60, 1)
    result.update(skill_score=skill,schedule_score=schedule,preference_score=pref,reasons=reasons,warnings=warnings,weekly_breakdown=weeks,algorithm_version="v4-daily-mandatory-gate")
    return result

def recommend_opportunities(profile,rows,preference,jobs,feedback,today):
    out=[]
    for job in jobs:
        result=calculate_match(profile,rows,preference,job,today)
        if result["eligible"] and result["total_score"] is not None and result["total_score"]>=60 and feedback.get(job["id"], feedback.get(str(job["id"])))!="SKIPPED":
            out.append(dict(job=job,match=result,feedback=feedback.get(job["id"], feedback.get(str(job["id"]), ""))))
    out.sort(key=lambda x:x["job"]["id"])
    out.sort(key=lambda x:x["job"]["published_at"],reverse=True)
    out.sort(key=lambda x:x["match"]["total_score"],reverse=True)
    return out
