from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.accounts.models import UserRole, UserStatus
from apps.students.models import StudentProfile
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile, CompanyStatus
from apps.opportunities.models import (
    Opportunity,
    OpportunityStatus,
    WorkMode,
)
from apps.applications.models import Application, ApplicationStatus


User = get_user_model()


# ============================================================
# 1. CREATE USER
# ============================================================

def create_test_user(
    email,
    role=UserRole.STUDENT,
    **extra,
):
    defaults = {
        "role": role,
        "status": UserStatus.ACTIVE,
        "is_active": True,
        "verified_at": timezone.now(),
    }

    defaults.update(extra)

    return User.objects.create_user(
        email=email,
        password="TestOnly@12345",
        **defaults,
    )


# ============================================================
# 2. CREATE STUDENT
# ============================================================

def create_test_student(index=1):
    user = create_test_user(
        email=f"student{index}@example.com",
        role=UserRole.STUDENT,
    )

    return StudentProfile.objects.create(
        user=user,
        full_name=f"Test Student {index}",
        year=3,
        bio="Student profile for unit testing.",
    )


# ============================================================
# 3. CREATE COMPANY
# ============================================================

def create_test_company(index=1):
    user = create_test_user(
        email=f"employer{index}@example.com",
        role=UserRole.EMPLOYER,
    )

    return CompanyProfile.objects.create(
        user=user,
        name=f"Test Company {index}",
        tax_code=f"{9000000000 + index}",
        description="Company for unit testing.",
        field="Information Technology",
        address="Da Nang",
        contact_name=f"Test Contact {index}",
        contact_email=f"contact{index}@example.com",
        status=CompanyStatus.VERIFIED,
    )


# ============================================================
# 4. CREATE ADMIN
# ============================================================

def create_test_admin(index=1):
    return User.objects.create_superuser(
        email=f"admin{index}@example.com",
        password="TestOnly@12345",
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        verified_at=timezone.now(),
    )


# ============================================================
# 5. CREATE OPPORTUNITY
# ============================================================

def create_test_opportunity(company, index=1, **extra):
    today = timezone.localdate()

    defaults = {
        "company": company,
        "position": Position.objects.get_or_create(name="Developer", field="IT")[0],
        "title": f"IT Learning Opportunity {index}",
        "description": "Opportunity for unit testing.",
        "location": "Da Nang",
        "mode": WorkMode.ONSITE,
        "slots": 5,
        "start_date": today + timedelta(days=15),
        "end_date": today + timedelta(days=90),
        "hours_per_week": 20,
        "deadline": today + timedelta(days=7),
        "benefits": "Technical mentoring.",
        "conditions": "Basic programming knowledge.",
        "status": OpportunityStatus.PUBLISHED,
        "published_at": timezone.now(),
    }

    defaults.update(extra)

    return Opportunity.objects.create(**defaults)


# ============================================================
# 6. CREATE APPLICATION
# ============================================================

def create_test_application(
    student,
    opportunity,
    status=ApplicationStatus.SUBMITTED,
    **extra,
):
    defaults = {
        "student": student,
        "opportunity": opportunity,
        "status": status,
        "cover_note": "Application for unit testing.",
    }

    defaults.update(extra)

    return Application.objects.create(**defaults)


# ============================================================
# 7. CREATE SHARED TEST DATA
# ============================================================

def create_shared_test_data():
    student1 = create_test_student(index=1)
    student2 = create_test_student(index=2)

    company1 = create_test_company(index=1)
    company2 = create_test_company(index=2)

    admin = create_test_admin(index=1)

    opportunity1 = create_test_opportunity(
        company=company1,
        index=1,
    )

    opportunity2 = create_test_opportunity(
        company=company2,
        index=2,
    )

    application1 = create_test_application(
        student=student1,
        opportunity=opportunity1,
    )

    return {
        "student1": student1,
        "student2": student2,
        "company1": company1,
        "company2": company2,
        "admin": admin,
        "opportunity1": opportunity1,
        "opportunity2": opportunity2,
        "application1": application1,
    }