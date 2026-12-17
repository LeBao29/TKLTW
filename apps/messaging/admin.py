from django.contrib import admin

from apps.applications.admin import ReadOnlyAdmin

from .models import Message


@admin.register(Message)
class MessageAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "application",
        "sender",
        "recipient",
        "read_status",
        "created_at",
    )

    list_filter = (
        "created_at",
    )

    search_fields = (
        "sender__email",
        "recipient__email",
        "application__opportunity__title",
    )

    list_select_related = (
        "application",
        "sender",
        "recipient",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    exclude = ("body", "attachment", "attachment_name", "attachment_size")

    @admin.display(
        boolean=True,
        description="Đã đọc",
    )
    def read_status(self, obj):
        return obj.is_read