from .postgres_schema_base_settings import *
import os
from django.core.exceptions import ImproperlyConfigured
mode = os.environ.get('INTERNDN_RUNTIME_MODE', 'runtime')
if mode not in ('migration', 'runtime'):
    raise ImproperlyConfigured('Invalid runtime validation mode')
user = 'interndn_migrator' if mode == 'migration' else 'interndn_runtime'
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'HOST': '127.0.0.1', 'PORT': '5433', 'NAME': 'interndn_phase6_runtime', 'USER': user, 'PASSWORD': required_env('INTERNDN_ISOLATED_' + mode.upper() + '_PASSWORD'), 'CONN_MAX_AGE': 0, 'TEST': {'NAME': 'interndn_phase6_runtime_disposable'}}}
