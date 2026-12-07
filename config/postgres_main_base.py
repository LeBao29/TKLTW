"""Local main database integration, not public production deployment."""
import os
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured
from .test_settings import *
load_dotenv(BASE_DIR / '.env', override=False, encoding='utf-8-sig')
def required_env(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise ImproperlyConfigured('Missing '+name)
    return value
SECRET_KEY = required_env('DJANGO_SECRET_KEY')
INSTALLED_APPS = [*INSTALLED_APPS, 'apps.catalogs.apps.CatalogsConfig', 'apps.students.apps.StudentsConfig', 'apps.companies.apps.CompaniesConfig', 'apps.schedules.apps.SchedulesConfig', 'apps.matching.apps.MatchingConfig', 'apps.applications.apps.ApplicationsConfig', 'apps.messaging.apps.MessagingConfig', 'apps.interviews.apps.InterviewsConfig', 'apps.progress.apps.ProgressConfig', 'apps.notifications.apps.NotificationsConfig', 'apps.moderation.apps.ModerationConfig', 'apps.dashboard.apps.DashboardConfig']
ROOT_URLCONF = 'config.schema_test_urls'
MIGRATION_MODULES = {}
DEBUG = False
ALLOWED_HOSTS = ['localhost', '127.0.0.1']
def main_database(role, password_var):
    return {'default': {'ENGINE':'django.db.backends.postgresql', 'HOST':'127.0.0.1', 'PORT':'5432', 'NAME':'HETHONGHOCVIEC', 'USER':role, 'PASSWORD':required_env(password_var), 'CONN_MAX_AGE':0, 'OPTIONS':{'connect_timeout':5}, 'TEST':{'NAME':'interndn_main_profile_test_forbidden'}}}
