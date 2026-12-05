from django.contrib import admin

from .models import Major, Position, School, Skill


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "created_at")
    search_fields = ("name", "address")


@admin.register(Major)
class MajorAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "created_at")
    list_filter = ("school",)
    search_fields = ("name", "school__name")


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ("name", "field", "created_at")
    list_filter = ("field",)
    search_fields = ("name", "field")


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("name", "category")
