from .postgres_migration_settings import *
# Test runner uses this fixed disposable database; no --keepdb.
DATABASES = {'default': {**DATABASES['default'], 'TEST': {'NAME': 'interndn_phase6_test'}}}
