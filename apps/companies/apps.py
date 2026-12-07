from django.apps import AppConfig


class CompaniesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.companies"
    verbose_name = "Hồ sơ doanh nghiệp"

    def ready(self):
        from . import signals  # noqa: F401
