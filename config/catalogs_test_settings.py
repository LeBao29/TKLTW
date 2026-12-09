"""Phase 5 isolated SQLite verification; never use for PostgreSQL."""
from .test_settings import *

INSTALLED_APPS = [*INSTALLED_APPS, 'apps.catalogs.apps.CatalogsConfig']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
