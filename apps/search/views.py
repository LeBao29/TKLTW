from django.core.paginator import Paginator
from django.shortcuts import render


from apps.matching.services import public_jobs,match,student_snapshot
from apps.students.models import StudentProfile
from apps.accounts.permissions import _allowed
from apps.schedules.models import WorkSchedule

def public_home(request):
    """Public landing page: real, currently visible opportunities only."""
    latest_jobs = list(public_jobs()[:7])
    return render(request, "search/home.html", {
        "featured_jobs": latest_jobs[:3],
        "hero_jobs": latest_jobs,
    })


def real_opportunities(request):
    student=StudentProfile.objects.filter(user=request.user).first() if _allowed(request.user,("STUDENT",)) else None
    snapshot=student_snapshot(student) if student else None
    rows=[]
    for opp in public_jobs():
        result=match(student,opp,snapshot) if student else {}
        rows.append(dict(id=opp.pk,title=opp.title,company=opp.company.name,position=opp.position.name,field=opp.position.field,location=opp.location,mode=opp.mode,hours_per_week=opp.hours_per_week,skills=[r.skill.name for r in opp.opportunityrequirement_set.all()],description=opp.description,verified=True,match_score=result.get("total_score"),skill_score=result.get("skill_score"),schedule_score=result.get("schedule_score"),preference_score=result.get("preference_score"),schedule_compatible=result.get("eligible",False),reasons=result.get("reasons",[])))
    rows.sort(key=lambda x:(x["match_score"] is None,-(x["match_score"] or 0)))
    return rows

def opportunity_search(request):
    # Lấy tiêu chí từ URL.
    keyword = request.GET.get("q", "").strip()
    location = request.GET.get("location", "").strip()
    mode = request.GET.get("mode", "").strip().upper()
    skill = request.GET.get("skill", "").strip()
    field = request.GET.get("field", "").strip()
    schedule = request.GET.get("schedule", "").strip()
    selected_id = request.GET.get("selected", "").strip()

    results = real_opportunities(request)

    # Tìm theo tiêu đề, doanh nghiệp, vị trí, mô tả và kỹ năng.
    if keyword:
        keyword_lower = keyword.casefold()

        results = [
            item for item in results
            if keyword_lower in item["title"].casefold()
            or keyword_lower in item["company"].casefold()
            or keyword_lower in item["position"].casefold()
            or keyword_lower in item["description"].casefold()
            or any(
                keyword_lower in name.casefold()
                for name in item["skills"]
            )
        ]

    # Lọc theo địa điểm.
    if location:
        location_lower = location.casefold()

        results = [
            item for item in results
            if location_lower in item["location"].casefold()
        ]

    # Lọc theo hình thức làm việc.
    valid_modes = {"ONSITE", "REMOTE", "HYBRID"}

    if mode in valid_modes:
        results = [
            item for item in results
            if item["mode"] == mode
        ]

    # Lọc theo kỹ năng.
    if skill:
        skill_lower = skill.casefold()

        results = [
            item for item in results
            if any(
                skill_lower in name.casefold()
                for name in item["skills"]
            )
        ]

    # Lọc theo lĩnh vực.
    if field:
        results = [
            item for item in results
            if item["field"].casefold() == field.casefold()
        ]

    # Lọc theo lịch phù hợp (dữ liệu minh họa).
    if schedule == "compatible":
        results = [
            item for item in results
            if item["schedule_compatible"]
        ]

    # Phân trang.
    paginator = Paginator(results, 5)
    page_number = request.GET.get("page")
    if not page_number and selected_id:
        for index, item in enumerate(results):
            if str(item["id"]) == selected_id:
                page_number = index // paginator.per_page + 1
                break
    page_obj = paginator.get_page(page_number)

    # Chọn cơ hội cần hiển thị ở khung chi tiết bên phải.
    visible_items = list(page_obj.object_list)

    selected_opportunity = next(
        (
            item for item in visible_items
            if str(item["id"]) == selected_id
        ),
        visible_items[0] if visible_items else None,
    )

    weekday_names = (
        "Thứ Hai",
        "Thứ Ba",
        "Thứ Tư",
        "Thứ Năm",
        "Thứ Sáu",
        "Thứ Bảy",
        "Chủ nhật",
    )
    work_schedules = []
    if selected_opportunity:
        schedules = WorkSchedule.objects.filter(
            opportunity_id=selected_opportunity["id"]
        ).order_by("weekday", "start_time")
        for item in schedules:
            work_schedules.append({
                "weekday": weekday_names[item.weekday],
                "start_time": f"{item.start_time // 60:02}:{item.start_time % 60:02}",
                "end_time": f"{item.end_time // 60:02}:{item.end_time % 60:02}",
                "valid_from": item.valid_from.strftime("%d/%m/%Y"),
                "valid_to": item.valid_to.strftime("%d/%m/%Y"),
            })

    existing_application_id = None
    if selected_opportunity and _allowed(request.user, ('STUDENT',)):
        from apps.applications.models import Application
        existing_application_id = Application.objects.filter(student__user=request.user, opportunity_id=selected_opportunity['id']).values_list('pk', flat=True).first()

    context = {
        'existing_application_id': existing_application_id,
        "work_schedules": work_schedules,
        "page_obj": page_obj,
        "selected_opportunity": selected_opportunity,
        "selected_id": (
            selected_opportunity["id"]
            if selected_opportunity
            else None
        ),
        "keyword": keyword,
        "location": location,
        "mode": mode,
        "skill": skill,
        "field": field,
        "schedule": schedule,
        "total_results": paginator.count,
    }

    return render(
        request,
        "search/search_results.html",
        context,
    )
