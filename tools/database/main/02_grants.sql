\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'HETHONGHOCVIEC' OR current_user <> 'postgres' OR inet_server_port() <> 5432 OR lower(replace(current_setting('data_directory'),chr(92),'/')) <> 'c:/program files/postgresql/18/data' THEN RAISE EXCEPTION 'Wrong target'; END IF;
 IF (SELECT count(*) FROM public.django_migrations) <> 39 THEN RAISE EXCEPTION 'Unexpected migration count'; END IF;
 IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','S') AND pg_get_userbyid(c.relowner)<>'interndn_owner') THEN RAISE EXCEPTION 'Wrong owner'; END IF;
END $$;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO interndn_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO interndn_runtime;
REVOKE ALL ON public.django_migrations FROM interndn_runtime;
REVOKE UPDATE, DELETE, TRUNCATE ON public.applications_applicationhistory, public.moderation_auditlog, public.moderation_moderationrecord, public.moderation_reportreply FROM interndn_runtime, PUBLIC;
COMMIT;
