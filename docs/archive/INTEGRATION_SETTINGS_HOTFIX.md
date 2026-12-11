# Integration settings hotfix

Default config.settings uses the complete app registry and URL configuration already defined by config.schema_test_settings, but enables actual migrations and uses a separate local SQLite file db_full_local.sqlite3. The historic layered test and PostgreSQL migration/runtime profiles keep their original base inheritance through config.base_settings. config.postgres_settings now inherits the full registry; do not run migrate or tests against the main PostgreSQL instance without approval.

Run:
- python manage.py check --settings=config.settings
- python manage.py test --settings=config.settings -v 2
- python manage.py test apps --settings=config.schema_test_settings -v 2 (model-only disposable regression)
- python -m django test bao_demo --settings=bao_demo.settings -v 2

Default test discovery runs apps, not the standalone preview or database validation scripts. This change does not integrate the demo into authenticated production URLs, change models/migrations, or apply migrations. A fresh local SQLite database needs migrations before data-backed pages work; do not reuse an older partial-app database. Tests not executed by this hotfix author.
