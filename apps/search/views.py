from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.urls import reverse
from apps.accounts.permissions import role_required
from apps.students.services import get_or_create_student_profile
from .models import Favorite
from .filters import filter_values, filter_query, parse_period, overlaps_period
from apps.catalogs.models import Position


from apps.matching.services import public_jobs,match,student_snapshot
from apps.students.models import StudentProfile
from apps.accounts.permissions import _allowed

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
        rows.append(dict(id=opp.pk,title=opp.title,company=opp.company.name,company_id=opp.company_id,company_user_id=opp.company.user_id,company_logo=bool(opp.company.logo),position=opp.position.name,position_id=opp.position_id,field=opp.position.field,location=opp.location,mode=opp.mode,hours_per_week=opp.hours_per_week,start_date=opp.start_date,end_date=opp.end_date,deadline=opp.deadline,slots=opp.slots,conditions=opp.conditions,benefits=opp.benefits,allowance=opp.allowance,skills=[r.skill.name for r in opp.opportunityrequirement_set.all()],description=opp.description,verified=True,match_score=result.get("total_score"),provisional_score=result.get("provisional_score"),skill_score=result.get("skill_score"),schedule_score=result.get("schedule_score"),preference_score=result.get("preference_score"),schedule_compatible=result.get("schedule_compatible",False),employer_schedule_missing=result.get("employer_schedule_missing", False),match_label=result.get("label"),matched_hours=result.get("matched_hours"),duration_score=result.get("duration_score"),daily_breakdown=result.get("daily_breakdown",[]),mandatory_conflict=result.get("mandatory_conflict",False),weekly_offered_hours=result.get("weekly_offered_hours"),goal_warnings=result.get("goal_warnings",[]),required_hours=result.get("required_hours"),reasons=result.get("reasons",[]),warnings=result.get("warnings",[]),has_student_profile=bool(student)))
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
    position = request.GET.get("position", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()
    period_start, period_end, date_error = parse_period(date_from, date_to)
    positions = list(Position.objects.order_by("field", "name", "pk"))
    fields = sorted({item.field for item in positions}, key=str.casefold)
    selected_id = request.GET.get("selected", "").strip()

    results = real_opportunities(request)
    student = StudentProfile.objects.filter(user=request.user).first() if _allowed(request.user, ("STUDENT",)) else None
    favorite_ids = set(Favorite.objects.filter(student=student).values_list("opportunity_id", flat=True)) if student else set()
    favorites_only = request.GET.get("favorites") == "1" and student is not None
    if favorites_only:
        results = [item for item in results if item["id"] in favorite_ids]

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

    # Lọc chính xác theo vị trí trong danh mục.
    if position:
        results = [item for item in results if str(item["position_id"]) == position]

    # Khoảng học việc giao với khoảng ngày đã chọn (bao gồm hai đầu mút).
    if date_error:
        results = []
    elif period_start or period_end:
        results = [item for item in results if overlaps_period(item, period_start, period_end)]

    # Lọc theo lịch phù hợp.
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

    existing_application_id = None
    has_withdrawn_application = False
    if selected_opportunity and _allowed(request.user, ('STUDENT',)):
        from apps.applications.models import Application, ApplicationStatus
        attempts = Application.objects.filter(student__user=request.user, opportunity_id=selected_opportunity['id'])
        existing_application_id = attempts.exclude(status=ApplicationStatus.WITHDRAWN).values_list('pk', flat=True).first()
        if not existing_application_id:
            has_withdrawn_application = attempts.filter(status=ApplicationStatus.WITHDRAWN).exists()

    interviews = []
    if existing_application_id:
        from apps.interviews.models import Interview
        interviews = Interview.objects.filter(application_id=existing_application_id, status__in=["PENDING", "CONFIRMED"], application__status__in=["SUBMITTED", "REVIEWING", "INTERVIEW", "OFFERED"]).order_by("starts_at")

    context = {
        "favorites_only": favorites_only,
        "is_favorite": bool(selected_opportunity and selected_opportunity["id"] in favorite_ids),
        "interviews": interviews,
        'existing_application_id': existing_application_id,
        'has_withdrawn_application': has_withdrawn_application,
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
        "position": position,
        "positions": positions,
        "fields": fields,
        "date_from": date_from,
        "date_to": date_to,
        "date_error": date_error,
        "filter_values": filter_values(request.GET),
        "filter_query": filter_query(request.GET, favorites="1" if favorites_only else ""),
        "favorites_toggle_query": filter_query(request.GET, favorites="" if favorites_only else "1"),
        "total_results": paginator.count,
    }

    return render(
        request,
        "search/search_results.html",
        context,
    )


@role_required("STUDENT")
@require_POST
def favorite_update(request, pk):
    student = get_or_create_student_profile(request.user)
    if request.POST.get("action") == "remove":
        Favorite.objects.filter(student=student, opportunity_id=pk).delete()
    elif request.POST.get("action") == "add":
        opportunity = get_object_or_404(public_jobs(), pk=pk)
        Favorite.objects.get_or_create(student=student, opportunity=opportunity)
    return redirect(reverse("search:opportunity_search") + "?" + filter_query(request.POST, selected=pk))
