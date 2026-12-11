# TKLTW
Xây Dựng Hệ Thống Tìm Kiếm Việc Làm Cho Sinh Viên CNTT Trung Tâm Đà Nẵng


## Active local settings

| Settings module | Purpose |
| --- | --- |
| config.settings | Full local SQLite development, real migrations |
| config.schema_test_settings | Disposable in-memory SQLite model tests, migrations disabled |
| config.postgres_main_runtime_settings | Main local PostgreSQL, runtime role |
| config.postgres_main_migration_settings | Main local PostgreSQL, owner role, approved migration operations only |

The full installed-app list is defined once in config.schema_test_settings and reused by full local and PostgreSQL profiles. PostgreSQL profiles explicitly restore real migrations and their own database configuration. The older staged test and isolated database settings remain available for historical tests and database audit tools; do not deploy them publicly. No production cloud settings are provided by this cleanup.

Local regression:

```powershell
python manage.py check
python manage.py test apps --settings=config.schema_test_settings --noinput -v 1
python manage.py makemigrations --check --dry-run --settings=config.settings
```

Historical notes: [docs/archive](docs/archive/README.md).
