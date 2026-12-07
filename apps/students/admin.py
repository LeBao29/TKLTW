from django.contrib import admin

from .models import Certificate, Preference, StudentCV, StudentProfile, StudentSkill


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "major", "year", "updated_at")
    search_fields = ("full_name", "user__email")


@admin.register(StudentCV)
class StudentCVAdmin(admin.ModelAdmin):
    list_display = ("title", "student", "is_current", "created_at")


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ("name", "student", "issuer", "status", "issue_date")
    list_filter = ("status",)


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ("student", "skill", "level")


@admin.register(Preference)
class PreferenceAdmin(admin.ModelAdmin):
    list_display = ("student", "position", "mode", "location")
