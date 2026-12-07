from django.contrib import admin

from apps.applications.admin import ReadOnlyAdmin

from .models import Interview


@admin.register(Interview)
class InterviewAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "application",
        "starts_at",
        "ends_at",
        "mode",
        "status",
    )

    list_filter = (
        "mode",
        "status",
        "starts_at",
    )

    search_fields = (
        "application__student__full_name",
        "application__opportunity__title",
    )

    list_select_related = ("application",)

    ordering = ("-starts_at",)

    list_per_page = 25

    exclude = ("location_or_link",)