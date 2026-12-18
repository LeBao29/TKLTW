"""Run using project .venv Python; no Django startup or migration."""
import os, json, getpass
from pathlib import Path
import psycopg
from psycopg import sql
from dotenv import dotenv_values
cfg = {**dotenv_values(Path('.env'), encoding='utf-8-sig'), **os.environ}
user = input('Main database user [' + (cfg.get('DB_USER') or 'postgres') + ']: ').strip() or cfg.get('DB_USER') or 'postgres'
password = getpass.getpass('Main database password: ')
checks = [
 ('FR01','accounts_verificationtoken',['attempts'],"attempts IS NULL OR attempts NOT BETWEEN 0 AND 5"),
 ('FR02','moderation_moderationrecord',['from_status','to_status'],"from_status IS NULL OR to_status IS NULL OR from_status NOT IN ('DRAFT','PENDING','PUBLISHED','REJECTED','PAUSED','CLOSED','EXPIRED','REMOVED') OR to_status NOT IN ('DRAFT','PENDING','PUBLISHED','REJECTED','PAUSED','CLOSED','EXPIRED','REMOVED')"),
]
cols=['status','description','location','deadline','hours_per_week','mode','slots']
missing="(description IS NULL OR description = '' OR location IS NULL OR location = '' OR deadline IS NULL OR hours_per_week IS NULL OR mode IS NULL OR slots IS NULL)"
checks += [('PD03','opportunities_opportunity',cols,"status IS NULL OR (status <> 'DRAFT' AND "+missing+")"),('PD03_REJECTED_REMOVED','opportunities_opportunity',cols,"status IN ('REJECTED','REMOVED') AND "+missing)]
with psycopg.connect(host='127.0.0.1',port=5432,dbname='HETHONGHOCVIEC',user=user,password=password,connect_timeout=5,options='-c default_transaction_read_only=on -c statement_timeout=60000 -c lock_timeout=3000',autocommit=True) as conn:
 with conn.cursor() as c:
  c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
  try:
   def query(label, q, args=None):
    c.execute(q,args); rows=c.fetchall(); print(label,json.dumps(rows,default=str,ensure_ascii=True)); return rows
   identity=query('IDENTITY',"SELECT current_database(),current_user,session_user,inet_server_addr()::text,inet_server_port(),current_setting('transaction_read_only'),current_setting('server_version'),current_schema()") [0]
   if identity[0]!='HETHONGHOCVIEC' or identity[3]!='127.0.0.1/32' and identity[3]!='127.0.0.1' or identity[4]!=5432 or identity[5]!='on' or identity[7]!='public': raise RuntimeError('Identity guard failed')
   query('DATABASE_SIZE', 'SELECT pg_database_size(current_database())')
   tables=query('TABLES',"SELECT schemaname,tablename,tableowner FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1,2")
   fields=query('COLUMNS',"SELECT table_name,column_name,data_type,is_nullable,column_default,character_maximum_length,numeric_precision,numeric_scale,is_identity FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position")
   query('CONSTRAINTS',"SELECT r.relname,c.conname,c.contype,c.convalidated,pg_get_constraintdef(c.oid) FROM pg_constraint c JOIN pg_class r ON r.oid=c.conrelid JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='public' ORDER BY 1,2")
   query('INDEXES',"SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY 1,2")
   query('TRIGGERS',"SELECT r.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid) FROM pg_trigger t JOIN pg_class r ON r.oid=t.tgrelid JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal ORDER BY 1,2")
   for code,table,required,predicate in checks:
    schemas=[s for s,t,o in tables if t==table]
    if not schemas: print(code,'NOT_APPLICABLE_TABLE_ABSENT'); continue
    if schemas!=['public']: print(code,'BLOCKED_SCHEMA_MISMATCH'); continue
    absent=set(required)-{r[1] for r in fields if r[0]==table}
    if absent: print(code,'BLOCKED_MISSING_COLUMNS',sorted(absent)); continue
    q=sql.SQL('SELECT count(*),count(*) FILTER (WHERE '+predicate+') FROM {}').format(sql.Identifier('public',table))
    c.execute(q); total,bad=c.fetchone(); print(code,'TOTAL',total,'VIOLATIONS',bad,'PASS' if bad==0 else 'BLOCKED')
   if any(s=='public' and t=='django_migrations' for s,t,o in tables): query('APPLIED_MIGRATIONS','SELECT app,name FROM public.django_migrations ORDER BY app,name')
   else: print('APPLIED_MIGRATIONS_TABLE_ABSENT')
   print('AUDIT_COLLECTION_COMPLETE')
  finally: c.execute('ROLLBACK')
