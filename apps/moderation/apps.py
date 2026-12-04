from django.apps import AppConfig


class ModerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.moderation"
    label = "moderation"
    verbose_name = "Xác minh, kiểm duyệt và vi phạm"
