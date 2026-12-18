from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError

from .models import Major, Position, School, Skill

DEFAULT_SCHOOLS = [
    (
        "Đại học Bách khoa - Đại học Đà Nẵng",
        "54 Nguyễn Lương Bằng, Liên Chiểu, Đà Nẵng",
        ["Công nghệ thông tin", "Kỹ thuật máy tính", "Khoa học dữ liệu và Trí tuệ nhân tạo"],
    ),
    (
        "Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn (VKU)",
        "470 Trần Đại Nghĩa, Ngũ Hành Sơn, Đà Nẵng",
        ["Công nghệ thông tin", "Kỹ thuật phần mềm", "An toàn thông tin", "Trí tuệ nhân tạo"],
    ),
    (
        "Đại học Duy Tân",
        "254 Nguyễn Văn Linh, Thanh Khê, Đà Nẵng",
        ["Công nghệ phần mềm", "Khoa học máy tính", "Hệ thống thông tin quản lý"],
    ),
    (
        "Đại học FPT Đà Nẵng",
        "Khu đô thị FPT City, Ngũ Hành Sơn, Đà Nẵng",
        ["Kỹ thuật phần mềm", "An toàn thông tin", "Trí tuệ nhân tạo"],
    ),
    (
        "Đại học Sư phạm Kỹ thuật - Đại học Đà Nẵng",
        "48 Cao Thắng, Hải Châu, Đà Nẵng",
        ["Công nghệ thông tin"],
    ),
]

DEFAULT_POSITIONS = [
    ("Phát triển Web", "Backend Developer Intern"),
    ("Phát triển Web", "Frontend Developer Intern"),
    ("Phát triển Web", "Full-stack Developer Intern"),
    ("Phát triển Di động", "Mobile Developer Intern (Flutter/React Native)"),
    ("Dữ liệu & AI", "Data Analyst Intern"),
    ("Dữ liệu & AI", "AI / Machine Learning Intern"),
    ("Kiểm thử phần mềm", "QA / Tester Intern"),
    ("Thiết kế sản phẩm", "UI/UX Design Intern"),
    ("Hạ tầng & Bảo mật", "DevOps Intern"),
]

DEFAULT_SKILLS = [
    ("Ngôn ngữ lập trình", "Python"),
    ("Ngôn ngữ lập trình", "JavaScript"),
    ("Ngôn ngữ lập trình", "TypeScript"),
    ("Ngôn ngữ lập trình", "Java"),
    ("Ngôn ngữ lập trình", "C#"),
    ("Ngôn ngữ lập trình", "SQL"),
    ("Framework & Thư viện", "Django"),
    ("Framework & Thư viện", "React"),
    ("Framework & Thư viện", "Bootstrap"),
    ("Framework & Thư viện", "Flutter"),
    ("Cơ sở dữ liệu", "PostgreSQL"),
    ("Cơ sở dữ liệu", "MySQL"),
    ("Công cụ & Quy trình", "Git"),
    ("Công cụ & Quy trình", "Docker"),
    ("Thiết kế", "Figma"),
]


def delete_catalog_item(obj) -> None:
    """Xóa mục danh mục; chặn xóa nếu đã được hồ sơ hoặc tin học việc tham chiếu."""
    try:
        obj.delete()
    except ProtectedError as exc:
        raise ValidationError(
            "Không thể xóa mục danh mục này vì đang được dữ liệu khác sử dụng."
        ) from exc


@transaction.atomic
def seed_default_catalogs() -> dict[str, int]:
    """Khởi tạo dữ liệu danh mục CNTT Đà Nẵng mặc định (idempotent)."""
    created = {"schools": 0, "majors": 0, "positions": 0, "skills": 0}
    for school_name, address, majors in DEFAULT_SCHOOLS:
        school, was_created = School.objects.get_or_create(
            name=school_name, defaults={"address": address}
        )
        if was_created:
            created["schools"] += 1
        for major_name in majors:
            _, m_created = Major.objects.get_or_create(school=school, name=major_name)
            if m_created:
                created["majors"] += 1

    for field, pos_name in DEFAULT_POSITIONS:
        _, p_created = Position.objects.get_or_create(field=field, name=pos_name)
        if p_created:
            created["positions"] += 1

    for category, skill_name in DEFAULT_SKILLS:
        _, s_created = Skill.objects.get_or_create(category=category, name=skill_name)
        if s_created:
            created["skills"] += 1

    return created
