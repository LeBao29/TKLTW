from django.contrib import admin

from apps.applications.admin import ReadOnlyAdmin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "recipient",
        "type",
        "title",
        "read_status",
        "created_at",
    )

    list_filter = (
        "type",
        "created_at",
    )

    search_fields = (
        "recipient__email",
        "title",
    )

    list_select_related = ("recipient",)

    ordering = ("-created_at",)

    list_per_page = 25

    @admin.display(
        boolean=True,
        description="Đã đọc",
    )
    def read_status(self, obj):
        return obj.is_read