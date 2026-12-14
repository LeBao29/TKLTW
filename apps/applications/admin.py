from django.contrib import admin

from .models import Application, ApplicationHistory


class ReadOnlyAdmin(admin.ModelAdmin):
    """Admin chỉ dùng để quan sát dữ liệu nghiệp vụ."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Application)
class ApplicationAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "student",
        "opportunity",
        "status",
        "submitted_at",
    )

    list_filter = (
        "status",
        "submitted_at",
    )

    search_fields = (
        "student__full_name",
        "opportunity__title",
        "student__user__email",
    )

    list_select_related = (
        "student",
        "opportunity",
    )

    ordering = ("-submitted_at",)

    list_per_page = 25

    exclude = ("cv_file_snapshot",)


@admin.register(ApplicationHistory)
class ApplicationHistoryAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "application",
        "from_status",
        "to_status",
        "actor",
        "created_at",
    )

    list_filter = (
        "from_status",
        "to_status",
        "created_at",
    )

    search_fields = (
        "application__student__full_name",
        "application__opportunity__title",
        "actor__email",
        "reason",
    )

    list_select_related = (
        "application",
        "actor",
    )

    ordering = ("-created_at",)

    list_per_page = 25