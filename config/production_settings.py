"""Cloud preview settings for Render and Neon; never uses the local database."""
import os
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from .settings import *

def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing {name}")
    return value

SECRET_KEY = required_env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]
render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if render_host and render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_host)
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Missing DJANGO_ALLOWED_HOSTS or RENDER_EXTERNAL_HOSTNAME")
CSRF_TRUSTED_ORIGINS = ["https://" + h for h in ALLOWED_HOSTS if h != "*"]
DATABASES = {"default": dj_database_url.parse(required_env("DATABASE_URL"), conn_max_age=0, ssl_require=True)}
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Cloud requires PostgreSQL")
DATABASES["default"]["OPTIONS"]["connect_timeout"] = 10
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
MIGRATION_MODULES = {}
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]
MIDDLEWARE = [*MIDDLEWARE]
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600
SECURE_CONTENT_TYPE_NOSNIFF = True
EMAIL_PROVIDER = os.environ.get("EMAIL_PROVIDER", "resend").strip().lower()
_EMAIL_BACKENDS = {"resend": "config.cloud_email.ResendEmailBackend",
                   "brevo": "config.cloud_email.BrevoEmailBackend"}
if EMAIL_PROVIDER not in _EMAIL_BACKENDS:
    raise ImproperlyConfigured("EMAIL_PROVIDER must be resend or brevo")
EMAIL_BACKEND = _EMAIL_BACKENDS[EMAIL_PROVIDER]
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "noreply@interndn.invalid")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")

BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()

# Private durable media; existing Django authorization views serve files.
_media_vars = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET")
if any(os.environ.get(k) for k in _media_vars):
    STORAGES["default"] = {"BACKEND": "core.supabase_storage.SupabaseStorage", "OPTIONS": {
        "project_url": required_env("SUPABASE_URL"),
        "key": required_env("SUPABASE_SERVICE_ROLE_KEY"),
        "bucket": required_env("SUPABASE_STORAGE_BUCKET"),
    }}
