"""SQLite in-memory model verification ONLY; never deploy or use for migration validation."""
from .progress_test_settings import *
INSTALLED_APPS = [*INSTALLED_APPS, 'apps.moderation.apps.ModerationConfig', 'apps.dashboard.apps.DashboardConfig']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
# Existing moderation migration depends on opportunities.0001, not created until Phase 6.
# Synchronize current models ONLY in disposable tests; do not fake migrations.
MIGRATION_MODULES = {name: None for name in ('accounts','catalogs','students','companies','opportunities','search','schedules','matching','applications','messaging','interviews','progress','notifications','moderation','dashboard')}
ROOT_URLCONF = 'config.schema_test_urls'
