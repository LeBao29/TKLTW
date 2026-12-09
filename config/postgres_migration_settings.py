"""Legacy local migration sandbox; fixed database names, not main settings."""
from .postgres_schema_base_settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "interndn_phase6_sandbox",
        "USER": required_env("PHASE6_DB_USER"),
        "PASSWORD": required_env("PHASE6_DB_PASSWORD"),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"connect_timeout": 5},
        "TEST": {"NAME": "interndn_phase6_test"},
    }
}
