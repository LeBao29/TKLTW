"""Receiver tạo StudentProfile tự động khi đăng ký tài khoản sinh viên (hợp đồng accounts)."""
from django.dispatch import receiver

from apps.accounts.models import UserRole
from apps.accounts.signals import user_registered
from apps.catalogs.models import Major

from .models import StudentProfile


@receiver(user_registered)
def create_student_profile_on_register(sender, user, role, profile, **kwargs):
    if role != UserRole.STUDENT:
        return

    full_name = (profile.get("full_name") or "").strip() or user.email.split("@")[0]
    study_year = profile.get("study_year")
    major_obj = None
    major_name = (profile.get("major") or "").strip()
    school_name = (profile.get("school") or "").strip()
    if major_name:
        qs = Major.objects.select_related("school").filter(name__iexact=major_name)
        if school_name:
            qs = qs.filter(school__name__iexact=school_name)
        major_obj = qs.first()

    StudentProfile.objects.update_or_create(
        user=user,
        defaults={
            "full_name": full_name,
            "major": major_obj,
            "year": study_year if isinstance(study_year, int) and study_year > 0 else None,
        },
    )
