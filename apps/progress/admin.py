from django.contrib import admin

from apps.applications.admin import ReadOnlyAdmin

from .models import Progress, Evaluation


@admin.register(Progress)
class ProgressAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "application",
        "report_date",
        "progress_percent",
        "created_at",
    )

    list_filter = (
        "report_date",
        "created_at",
    )

    search_fields = (
        "application__student__full_name",
        "application__opportunity__title",
    )

    list_select_related = ("application",)

    ordering = ("-report_date",)

    list_per_page = 25


@admin.register(Evaluation)
class EvaluationAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "application",
        "reviewer",
        "score",
        "is_final",
        "created_at",
    )

    list_filter = (
        "is_final",
        "created_at",
    )

    search_fields = (
        "application__student__full_name",
        "application__opportunity__title",
        "reviewer__email",
    )

    list_select_related = (
        "application",
        "reviewer",
        "progress",
    )

    ordering = ("-created_at",)

    list_per_page = 25