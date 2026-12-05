from django.apps import AppConfig


class StudentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.students"
    verbose_name = "Hồ sơ sinh viên"

    def ready(self):
        from . import signals  # noqa: F401
