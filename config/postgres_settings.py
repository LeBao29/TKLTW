"""Local PostgreSQL integration profile; not production settings."""
import os

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from .local_runtime_settings import *

load_dotenv(BASE_DIR / ".env", override=False, encoding="utf-8-sig")


def required_env(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise ImproperlyConfigured(
            f"Missing {name}. Copy .env.example to .env and configure local credentials."
        )
    return value


SECRET_KEY = required_env("DJANGO_SECRET_KEY")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "HETHONGHOCVIEC"),
        "USER": os.environ.get("DB_USER", "interndn_app"),
        "PASSWORD": required_env("DB_PASSWORD"),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"connect_timeout": 5},
    }
}
# Inherits accounts.User, integration URLs, local-only DEBUG and console OTP.
