\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'interndn_phase6_runtime' OR current_user <> 'interndn_migrator' THEN RAISE EXCEPTION 'Wrong target'; END IF;
 IF (SELECT count(*) FROM public.django_migrations) <> 39 THEN RAISE EXCEPTION 'Unexpected migration count'; END IF;
END $$;
CREATE ROLE interndn_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
\password interndn_runtime
REVOKE ALL ON DATABASE interndn_phase6_runtime FROM PUBLIC;
GRANT CONNECT ON DATABASE interndn_phase6_runtime TO interndn_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO interndn_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO interndn_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO interndn_runtime;
REVOKE ALL ON public.django_migrations FROM interndn_runtime;
REVOKE UPDATE, DELETE, TRUNCATE ON public.applications_applicationhistory, public.moderation_auditlog, public.moderation_moderationrecord, public.moderation_reportreply FROM interndn_runtime, PUBLIC;
COMMIT;
