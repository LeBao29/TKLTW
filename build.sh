#!/usr/bin/env bash
set -euo pipefail
export DJANGO_SETTINGS_MODULE=config.production_settings
python -m pip install -r requirements.txt
python manage.py check
python manage.py collectstatic --noinput
# Use a direct Neon owner connection for schema changes, never the local DB.
: "${MIGRATION_DATABASE_URL:?Set MIGRATION_DATABASE_URL to the direct Neon migration connection}"
DATABASE_URL="$MIGRATION_DATABASE_URL" python manage.py migrate --noinput
