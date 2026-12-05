from django.core.paginator import Paginator
from django.shortcuts import render


# Dữ liệu minh họa giao diện. Chưa phải dữ liệu PostgreSQL thật.
# Điểm phù hợp chỉ là số liệu mẫu để thử nghiệm bố cục.
SAMPLE_OPPORTUNITIES = [
    {
        "id": 1,
        "title": "Python Developer Intern",
        "company": "DataLab",
        "position": "Python Developer",
        "field": "Backend",
        "location": "Đà Nẵng",
        "mode": "HYBRID",
        "hours_per_week": 20,
        "skills": ["Python", "Django", "SQL", "Git"],
        "description": (
            "Phát triển backend với Python, Django và PostgreSQL."
        ),
        "match_score": 96,
        "skill_score": 100,
        "schedule_score": 90,
        "preference_score": 95,
        "schedule_compatible": True,
        "verified": True,
    },
    {
        "id": 2,
        "title": "Backend Developer Intern",
        "company": "Studio North",
        "position": "Backend Developer",
        "field": "Backend",
        "location": "Đà Nẵng",
        "mode": "HYBRID",
        "hours_per_week": 20,
        "skills": ["Python", "Django", "PostgreSQL"],
        "description": (
            "Tham gia xây dựng API và phát triển ứng dụng web."
        ),
        "match_score": 88,
        "skill_score": 90,
        "schedule_score": 85,
        "preference_score": 90,
        "schedule_compatible": True,
        "verified": True,
    },
    {
        "id": 3,
        "title": "Software Engineer Intern",
        "company": "DevSpace",
        "position": "Software Engineer",
        "field": "Backend",
        "location": "Đà Nẵng",
        "mode": "ONSITE",
        "hours_per_week": 20,
        "skills": ["Python", "SQL", "Git"],
        "description": (
            "Tham gia phát triển và kiểm thử phần mềm."
        ),
        "match_score": 82,
        "skill_score": 85,
        "schedule_score": 80,
        "preference_score": 80,
        "schedule_compatible": True,
        "verified": True,
    },
    {
        "id": 4,
        "title": "Front-end Developer Intern",
        "company": "Tech Danang",
        "position": "Front-end Developer",
        "field": "Frontend",
        "location": "Đà Nẵng",
        "mode": "HYBRID",
        "hours_per_week": 20,
        "skills": ["HTML", "CSS", "JavaScript"],
        "description": (
            "Xây dựng giao diện website responsive."
        ),
        "match_score": 81,
        "skill_score": 84,
        "schedule_score": 80,
        "preference_score": 78,
        "schedule_compatible": True,
        "verified": True,
    },
    {
        "id": 5,
        "title": "Data Analyst Intern",
        "company": "DataLab",
        "position": "Data Analyst",
        "field": "Data",
        "location": "Hà Nội",
        "mode": "REMOTE",
        "hours_per_week": 15,
        "skills": ["Python", "SQL", "Excel"],
        "description": (
            "Phân tích dữ liệu và xây dựng báo cáo."
        ),
        "match_score": 79,
        "skill_score": 85,
        "schedule_score": 75,
        "preference_score": 76,
        "schedule_compatible": False,
        "verified": True,
    },
    {
        "id": 6,
        "title": "Software Tester Intern",
        "company": "Quality Tech",
        "position": "Software Tester",
        "field": "QA",
        "location": "Đà Nẵng",
        "mode": "ONSITE",
        "hours_per_week": 20,
        "skills": ["Testing", "SQL", "Python"],
        "description": (
            "Viết test case và kiểm thử chức năng phần mềm."
        ),
        "match_score": 82,
        "skill_score": 80,
        "schedule_score": 85,
        "preference_score": 78,
        "schedule_compatible": True,
        "verified": True,
    },
]


def opportunity_search(request):
    # Lấy tiêu chí từ URL.
    keyword = request.GET.get("q", "").strip()
    location = request.GET.get("location", "").strip()
    mode = request.GET.get("mode", "").strip().upper()
    skill = request.GET.get("skill", "").strip()
    field = request.GET.get("field", "").strip()
    schedule = request.GET.get("schedule", "").strip()
    selected_id = request.GET.get("selected", "").strip()

    results = [item.copy() for item in SAMPLE_OPPORTUNITIES]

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
    page_obj = paginator.get_page(request.GET.get("page"))

    # Chọn cơ hội cần hiển thị ở khung chi tiết bên phải.
    visible_items = list(page_obj.object_list)

    selected_opportunity = next(
        (
            item for item in visible_items
            if str(item["id"]) == selected_id
        ),
        visible_items[0] if visible_items else None,
    )

    context = {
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
