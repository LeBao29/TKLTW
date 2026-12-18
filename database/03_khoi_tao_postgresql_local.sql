-- Run once in pgAdmin on the local PostgreSQL server (database postgres),
-- as your local database owner. Never commit a real database password.
CREATE DATABASE "HETHONGHOCVIEC" ENCODING 'UTF8';
-- Set local DB_NAME, DB_USER, DB_PASSWORD and DJANGO_SECRET_KEY in .env.
-- Then execute: python manage.py migrate --settings=config.postgres_settings
-- Django migrations are the authoritative PostgreSQL schema.
