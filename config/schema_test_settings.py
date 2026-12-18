"""SQLite in-memory model verification ONLY; never deploy or use for migration validation."""
from .test_settings import *
INSTALLED_APPS = [*INSTALLED_APPS,
    'apps.catalogs.apps.CatalogsConfig', 'apps.students.apps.StudentsConfig',
    'apps.companies.apps.CompaniesConfig', 'apps.schedules.apps.SchedulesConfig',
    'apps.matching.apps.MatchingConfig', 'apps.applications.apps.ApplicationsConfig',
    'apps.messaging.apps.MessagingConfig', 'apps.interviews.apps.InterviewsConfig',
    'apps.progress.apps.ProgressConfig', 'apps.notifications.apps.NotificationsConfig',
    'apps.moderation.apps.ModerationConfig', 'apps.dashboard.apps.DashboardConfig',
]
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
# Synchronize current models ONLY in disposable tests; do not fake migrations.
MIGRATION_MODULES = {name: None for name in ('accounts','catalogs','students','companies','opportunities','search','schedules','matching','applications','messaging','interviews','progress','notifications','moderation','dashboard')}
ROOT_URLCONF = 'config.application_urls'

INSTALLED_APPS = [*INSTALLED_APPS, "apps.mediafiles.apps.MediafilesConfig"]
MIGRATION_MODULES["mediafiles"] = None
