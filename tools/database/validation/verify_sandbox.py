import json
from pathlib import Path
from django.db import connection, transaction
from django.core.management import call_command
from django.db.migrations.executor import MigrationExecutor

def require(ok, message):
    if not ok: raise RuntimeError(message)
require(connection.vendor == 'postgresql' and connection.settings_dict['NAME'] == 'interndn_phase6_sandbox', 'Wrong settings')
with connection.cursor() as c:
    c.execute('SELECT current_database(), current_schema(), current_user')
    identity=c.fetchone(); print('DATABASE',identity)
    require(identity[:2]==('interndn_phase6_sandbox','public'),'Wrong actual database')
executor=MigrationExecutor(connection)
plan=[(m.app_label,m.name,back) for m,back in executor.migration_plan(executor.loader.graph.leaf_nodes())]
require(set(plan)=={('applications','0002_append_only',False),('moderation','0004_append_only',False)}, 'Unexpected migration plan: '+str(plan))
expected=json.loads(Path('tools/database/validation/expected_columns.json').read_text(encoding='utf-8'))
with transaction.atomic():
    with connection.cursor() as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute("SELECT table_name,column_name,data_type,character_maximum_length,numeric_precision,numeric_scale,is_nullable,is_identity FROM information_schema.columns WHERE table_schema='public'")
        actual={}
        for t,col,typ,length,p,s,n,i in c.fetchall():
            if t not in expected: continue
            typ={'character varying':f'varchar({length})','timestamp with time zone':'timestamptz','numeric':f'numeric({p},{s})'}.get(typ,typ)
            actual.setdefault(t,{})[col]=[typ,n=='YES',i=='YES']
        diffs=[(t,col,v,actual.get(t,{}).get(col)) for t,cols in expected.items() for col,v in cols.items() if actual.get(t,{}).get(col)!=v]
        extras=[(t,col) for t,cols in actual.items() for col in cols if col not in expected[t]]
        require(not diffs and not extras, 'DDS mismatch: '+str((diffs,extras)))
        print('DDS_COLUMNS PASS 284')
call_command('migrate',interactive=False)
with connection.cursor() as c:
    c.execute("SELECT event_object_table,trigger_name,event_manipulation FROM information_schema.triggers WHERE trigger_schema='public' AND trigger_name LIKE 'interndn_history_%' ORDER BY 1,2,3")
    rows=c.fetchall(); print('TRIGGERS',rows)
    require(len(rows)==12,'Expected 12 trigger event entries')
    c.execute("SELECT current_user, rolsuper FROM pg_roles WHERE rolname=current_user")
    print('ROLE',c.fetchone())
print('BATCH05 SANDBOX SCHEMA PASS; runtime role separation pending')
