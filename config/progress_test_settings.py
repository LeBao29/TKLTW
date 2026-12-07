"""Phase 5 batch 06: isolated SQLite, inherited from prior batch."""
from .applications_test_settings import *
INSTALLED_APPS = [*INSTALLED_APPS, 'apps.progress.apps.ProgressConfig', 'apps.notifications.apps.NotificationsConfig']
