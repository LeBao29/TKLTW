"""ORM adapter shared by search, dashboard and employer candidate views."""
from django.utils import timezone
from apps.schedules.weekly import WEEKLY_FROM,WEEKLY_TO,unique_weekly
from apps.schedules.models import StudentSchedule,Availability,StudentWorkPreference
from apps.moderation.opportunity_services import public_queryset
from .engine import calculate_match as calculate_snapshot
from .models import RecommendationFeedback

def interval(obj,kind=None):
    data=dict(weekday=obj.weekday,start_time=obj.start_time,end_time=obj.end_time,valid_from=obj.valid_from.isoformat(),valid_to=obj.valid_to.isoformat())
    if kind:
        data.update(kind=kind,valid_from=WEEKLY_FROM.isoformat(),valid_to=WEEKLY_TO.isoformat())
    return data

def student_snapshot(student):
    profile=dict(levels=dict(student.studentskill_set.values_list("skill_id","level")),preferences=[dict(position=p.position_id,mode=p.mode,location=p.location) for p in student.preference_set.all()])
    rows=[interval(r,"STUDY") for r in unique_weekly(StudentSchedule.objects.filter(student=student))]
    rows.extend(interval(r,r.kind) for r in unique_weekly(Availability.objects.filter(student=student)))
    p=StudentWorkPreference.objects.filter(student=student).first()
    pref=dict(max_hours_per_week=p.max_hours_per_week,available_from=p.available_from.isoformat(),available_to=p.available_to.isoformat()) if p else None
    return profile,rows,pref

def opportunity_snapshot(opp):
    return dict(id=opp.pk,position=opp.position_id,mode=opp.mode,location=opp.location,requirements=[(r.skill_id,r.min_level,r.required) for r in opp.opportunityrequirement_set.all()],shifts=[dict(interval(r),mandatory=r.mandatory) for r in opp.workschedule_set.all()],hours_per_week=opp.hours_per_week,start_date=opp.start_date.isoformat() if opp.start_date else None,end_date=opp.end_date.isoformat() if opp.end_date else None,deadline=opp.deadline.isoformat() if opp.deadline else "",published_at=opp.published_at.isoformat() if opp.published_at else "",status=opp.status)

def match(student,opp,snapshot=None):
    profile, rows, preference = snapshot if snapshot is not None else student_snapshot(student)
    job = opportunity_snapshot(opp)
    result = calculate_snapshot(profile, rows, preference, job, timezone.localdate())
    if "Thiếu dữ liệu lịch hoặc số giờ yêu cầu." in result["reasons"]:
        details = []
        if not preference:
            details.append("Sinh viên chưa lưu mục tiêu học việc (số giờ tối đa/tuần và khoảng ngày).")
        if not any(r["kind"] == "FREE" for r in rows):
            details.append("Sinh viên chưa khai báo khung giờ rảnh trong Thời khóa biểu.")
        if not job["shifts"]:
            details.append("Doanh nghiệp chưa khai báo ca tiếp nhận.")
        if not job["hours_per_week"] or not 1 <= job["hours_per_week"] <= 168:
            details.append("Số giờ học việc mỗi tuần của tin chưa hợp lệ.")
        if job["start_date"] and job["end_date"]:
            from datetime import date
            if not 0 <= (date.fromisoformat(job["end_date"]) - date.fromisoformat(job["start_date"])).days <= 366:
                details.append("Khoảng thời gian học việc của tin phải từ 0 đến 366 ngày.")
        if details:
            result["reasons"] = [r for r in result["reasons"] if r != "Thiếu dữ liệu lịch hoặc số giờ yêu cầu."] + details
    names={str(r.skill_id):r.skill.name for r in opp.opportunityrequirement_set.all()}
    result["warnings"]=[w.rsplit(": ",1)[0]+": "+names.get(w.rsplit(": ",1)[-1],w.rsplit(": ",1)[-1]) for w in result["warnings"]]
    return result

def public_jobs():
    return public_queryset().select_related("company","position").prefetch_related("opportunityrequirement_set__skill","workschedule_set").order_by("-published_at","pk")

def recommendations(student):
    snapshot=student_snapshot(student)
    feedback=dict(RecommendationFeedback.objects.filter(student=student).values_list("opportunity_id","action"))
    items=[]
    for opp in public_jobs():
        if feedback.get(opp.pk)=="SKIPPED": continue
        result=match(student,opp,snapshot)
        if result["eligible"] and result["total_score"] is not None and result["total_score"]>=60:
            items.append(dict(opportunity=opp,match=result,feedback=feedback.get(opp.pk,"")))
    items.sort(key=lambda item:-item["match"]["total_score"])
    return items
