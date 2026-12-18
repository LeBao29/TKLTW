"""Local InternDN runtime: no external hosting, database or mail provider."""
from .settings import *
from dotenv import load_dotenv
import os

load_dotenv(BASE_DIR / ".env", override=False, encoding="utf-8-sig")
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or SECRET_KEY

# Use the same private database file storage and lifecycle logic as the app.
STORAGES = {
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MIDDLEWARE = [
    *MIDDLEWARE,
    "apps.messaging.retention.MessageCleanupMiddleware",
    "apps.opportunities.lifecycle.OpportunityExpiryMiddleware",
]
STATIC_URL = "/static/"
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
