"""Local integration settings for Hieu accounts and Huy search."""
from .base_settings import *

INSTALLED_APPS = [*INSTALLED_APPS, "apps.accounts.apps.AccountsConfig"]
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.EmailOrPhoneBackend",
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:home"
LOGOUT_REDIRECT_URL = "accounts:login"
ROOT_URLCONF = "config.test_urls"
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates", BASE_DIR / "test_templates"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db_integration_test.sqlite3",
    }
}
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = "noreply@interndn.local"
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
DEBUG = True
# Moderation and dashboard remain disabled until their model dependencies exist.
