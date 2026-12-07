\set ON_ERROR_STOP on
\pset format unaligned
\pset tuples_only on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $$ BEGIN
 IF current_database() <> 'interndn_phase6_runtime' OR current_user <> 'interndn_migrator' OR inet_server_port() IS DISTINCT FROM 5433 OR current_setting('transaction_read_only') <> 'on' THEN RAISE EXCEPTION 'Unsafe audit target'; END IF;
 IF (SELECT count(*) FROM pg_tables WHERE schemaname='public') <> 41 OR (SELECT count(*) FROM public.django_migrations) <> 39 THEN RAISE EXCEPTION 'Unexpected inventory'; END IF;
END $$;
SELECT 'IDENTITY|' || current_database() || '|' || current_user || '|' || inet_server_port() || '|' || current_setting('transaction_read_only');
SELECT format('SELECT %L || ''|'' || count(*) || ''|'' || encode(sha256(convert_to(coalesce(string_agg(to_jsonb(t)::text, E''\\n'' ORDER BY to_jsonb(t)::text COLLATE "C"), ''''), ''UTF8'')), ''hex'') FROM %I.%I AS t;',tablename,schemaname,tablename) FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
SELECT 'ACL|' || encode(sha256(convert_to(coalesce(string_agg(c.relname || ':' || coalesce(c.relacl::text,'NULL'), E'\n' ORDER BY c.relname),''),'UTF8')),'hex') FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','S');
COMMIT;
SELECT 'AUDIT_PASS';
