\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'HETHONGHOCVIEC' OR current_user <> 'postgres' OR inet_server_port() <> 5432 OR lower(replace(current_setting('data_directory'),chr(92),'/')) <> 'c:/program files/postgresql/18/data' THEN RAISE EXCEPTION 'Wrong target'; END IF;
 IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('interndn_owner','interndn_runtime')) OR EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname<>'information_schema') THEN RAISE EXCEPTION 'Baseline changed'; END IF;
END $$;
CREATE ROLE interndn_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
CREATE ROLE interndn_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
\password interndn_owner
\password interndn_runtime
REVOKE ALL ON DATABASE "HETHONGHOCVIEC" FROM PUBLIC;
GRANT CONNECT ON DATABASE "HETHONGHOCVIEC" TO interndn_owner, interndn_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO interndn_owner;
GRANT USAGE ON SCHEMA public TO interndn_runtime;
COMMIT;
