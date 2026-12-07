"""Shared local PostgreSQL schema settings; not a runnable database profile."""
import os

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from .test_settings import *

load_dotenv(BASE_DIR / ".env", override=False, encoding="utf-8-sig")


def required_env(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise ImproperlyConfigured(
            f"Missing {name}. Copy .env.example to .env and configure local credentials."
        )
    return value


SECRET_KEY = required_env("DJANGO_SECRET_KEY")
INSTALLED_APPS = [*INSTALLED_APPS,
    'apps.catalogs.apps.CatalogsConfig', 'apps.students.apps.StudentsConfig',
    'apps.companies.apps.CompaniesConfig', 'apps.schedules.apps.SchedulesConfig',
    'apps.matching.apps.MatchingConfig', 'apps.applications.apps.ApplicationsConfig',
    'apps.messaging.apps.MessagingConfig', 'apps.interviews.apps.InterviewsConfig',
    'apps.progress.apps.ProgressConfig', 'apps.notifications.apps.NotificationsConfig',
    'apps.moderation.apps.ModerationConfig', 'apps.dashboard.apps.DashboardConfig',
]
ROOT_URLCONF = 'config.schema_test_urls'
MIGRATION_MODULES = {}

# Fail closed: concrete profiles must explicitly select their database.
DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
