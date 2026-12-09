"""Full local Django configuration. SQLite only by default.

Historical staged test settings inherit base_settings, not this module.
Use the explicitly named PostgreSQL profiles only for approved DB operations.
"""
from .schema_test_settings import *

# Local development database distinct from historical partial-app databases.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db_full_local.sqlite3",
    }
}
# Use real migrations in the default profile; schema_test_settings retains
# its separate model-only test configuration.
MIGRATION_MODULES = {}
TEST_RUNNER = "config.test_runner.IntegrationDiscoverRunner"
