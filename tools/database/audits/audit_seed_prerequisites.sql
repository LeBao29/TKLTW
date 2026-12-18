\set ON_ERROR_STOP on
BEGIN READ ONLY;
SELECT current_database(), current_user, inet_server_port(), current_setting('data_directory'), current_setting('transaction_read_only');
DO $$ BEGIN IF current_database() <> 'interndn_phase6_runtime' OR inet_server_port() IS DISTINCT FROM 5433 THEN RAISE EXCEPTION 'Wrong database or port'; END IF; END $$;
SELECT app,name FROM public.django_migrations ORDER BY id;
SELECT count(*) AS applied_migrations FROM public.django_migrations;
SELECT count(*) AS total_tables FROM pg_tables WHERE schemaname='public';
SELECT format('SELECT %L AS table_name, count(*) AS row_count FROM %I.%I;',tablename,schemaname,tablename) FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
SELECT rolname,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls FROM pg_roles WHERE rolname='interndn_runtime';
COMMIT;
