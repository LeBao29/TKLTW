"""Isolated SQLite tests; no production migration."""
from .profiles_test_settings import *
# Both apps are already registered in base settings. Empty migration packages
# otherwise prevent Django from synchronizing these new tables in test DB.
MIGRATION_MODULES = {'opportunities': None, 'search': None}
