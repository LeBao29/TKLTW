from django.db import migrations

SQL = "CREATE FUNCTION public.interndn_guard_applications_applicationhistory() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$ BEGIN\n \n RAISE EXCEPTION USING MESSAGE = 'InternDN append-only: ' || TG_TABLE_NAME || ' ' || TG_OP, ERRCODE = '55000';\n END; $$;\n CREATE TRIGGER interndn_history_row BEFORE UPDATE OR DELETE ON public.applications_applicationhistory FOR EACH ROW EXECUTE FUNCTION public.interndn_guard_applications_applicationhistory();\n CREATE TRIGGER interndn_history_truncate BEFORE TRUNCATE ON public.applications_applicationhistory FOR EACH STATEMENT EXECUTE FUNCTION public.interndn_guard_applications_applicationhistory();\n REVOKE UPDATE, DELETE, TRUNCATE ON public.applications_applicationhistory FROM PUBLIC;"
REVERSE = 'DROP TRIGGER interndn_history_truncate ON public.applications_applicationhistory; DROP TRIGGER interndn_history_row ON public.applications_applicationhistory; DROP FUNCTION public.interndn_guard_applications_applicationhistory();'

def forward(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(SQL)

def backward(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(REVERSE)

class Migration(migrations.Migration):
    dependencies = [('applications', '0001_initial')]
    operations = [migrations.RunPython(forward, backward)]
