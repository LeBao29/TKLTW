from django.core.paginator import Paginator
from django.shortcuts import render


# Dữ liệu mẫu để phát triển chức năng tìm kiếm độc lập.
# Sau này sẽ thay bằng truy vấn từ database PostgreSQL.
SAMPLE_OPPORTUNITIES = [
    {
        "id": 1,
        "title": "Thực tập sinh Python",
        "company": "DN Software",
        "position": "Backend Developer",
        "location": "Đà Nẵng",
        "mode": "ONSITE",
        "skills": ["Python", "Django", "SQL"],
        "description": "Tham gia phát triển API và ứng dụng web.",
    },
    {
        "id": 2,
        "title": "Thực tập sinh Front-end",
        "company": "Tech Danang",
        "position": "Front-end Developer",
        "location": "Đà Nẵng",
        "mode": "HYBRID",
        "skills": ["HTML", "CSS", "JavaScript"],
        "description": "Xây dựng giao diện website responsive.",
    },
    {
        "id": 3,
        "title": "Thực tập sinh Data Analyst",
        "company": "DataLab",
        "position": "Data Analyst",
        "location": "Hà Nội",
        "mode": "REMOTE",
        "skills": ["Python", "SQL", "Excel"],
        "description": "Phân tích và trực quan hóa dữ liệu.",
    },
    {
        "id": 4,
        "title": "Thực tập sinh Django",
        "company": "MTP Technology",
        "position": "Backend Developer",
        "location": "Đà Nẵng",
        "mode": "REMOTE",
        "skills": ["Python", "Django", "PostgreSQL"],
        "description": "Phát triển tính năng backend với Django.",
    },
    {
        "id": 5,
        "title": "Thực tập sinh kiểm thử phần mềm",
        "company": "Quality Tech",
        "position": "Software Tester",
        "location": "Đà Nẵng",
        "mode": "ONSITE",
        "skills": ["Testing", "SQL", "Python"],
        "description": "Viết test case và kiểm thử chức năng.",
    },
    {
        "id": 6,
        "title": "Thực tập sinh Java",
        "company": "CodeHub",
        "position": "Backend Developer",
        "location": "Huế",
        "mode": "HYBRID",
        "skills": ["Java", "SQL", "Git"],
        "description": "Phát triển ứng dụng backend bằng Java.",
    },
]


def opportunity_search(request):
    # Lấy các tiêu chí tìm kiếm từ URL.
    keyword = request.GET.get("q", "").strip()
    location = request.GET.get("location", "").strip()
    mode = request.GET.get("mode", "").strip().upper()
    skill = request.GET.get("skill", "").strip()

    results = SAMPLE_OPPORTUNITIES.copy()

    # Tìm theo tên cơ hội, doanh nghiệp, vị trí hoặc mô tả.
    if keyword:
        keyword_lower = keyword.casefold()

        results = [
            item for item in results
            if keyword_lower in item["title"].casefold()
            or keyword_lower in item["company"].casefold()
            or keyword_lower in item["position"].casefold()
            or keyword_lower in item["description"].casefold()
            or any(
                keyword_lower in s.casefold()
                for s in item["skills"]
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
                skill_lower in s.casefold()
                for s in item["skills"]
            )
        ]

    # Phân trang: mỗi trang hiển thị 5 cơ hội.
    paginator = Paginator(results, 5)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "keyword": keyword,
        "location": location,
        "mode": mode,
        "skill": skill,
        "total_results": paginator.count,
    }

    return render(request, "search/search_results.html", context)
