from pathlib import Path
import os, getpass, json, hashlib, datetime
import psycopg
with psycopg.connect(host='127.0.0.1', port=5432, dbname='HETHONGHOCVIEC', user='postgres', password=getpass.getpass('Main postgres password: '), options='-c default_transaction_read_only=on') as c:
    c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    identity=c.execute("SELECT current_database(),current_user,inet_server_port(),current_setting('transaction_read_only'),current_setting('data_directory')").fetchone()
    if identity[:4]!=('HETHONGHOCVIEC','postgres',5432,'on') or identity[4].replace(chr(92),'/').lower()!='c:/program files/postgresql/18/data': raise RuntimeError('Wrong target')
    queries={'database':"SELECT datname,pg_get_userbyid(datdba),datacl::text FROM pg_database WHERE datname=current_database()",'schema':"SELECT nspname,pg_get_userbyid(nspowner),nspacl::text FROM pg_namespace WHERE nspname='public'",'roles':"SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname IN ('interndn_owner','interndn_runtime')",'default_acl':"SELECT pg_get_userbyid(defaclrole),defaclnamespace,defaclobjtype,defaclacl::text FROM pg_default_acl",'relations':"SELECT n.nspname,c.relname,c.relkind,pg_get_userbyid(c.relowner),c.relacl::text FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname<>'information_schema'",'functions':"SELECT n.nspname,p.proname,pg_get_userbyid(p.proowner),p.proacl::text FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname<>'information_schema'",'extensions':"SELECT extname,extversion FROM pg_extension ORDER BY 1",'schemas':"SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg_%' AND nspname<>'information_schema' ORDER BY 1"}
    result={'identity':identity, **{k:c.execute(q).fetchall() for k,q in queries.items()}}
    c.rollback()
if result['roles'] or result['relations'] or result['functions'] or result['extensions']!=[('plpgsql','1.0')] or result['schemas']!=[('public',)]: raise RuntimeError('Baseline changed')
if result['database']!=[('HETHONGHOCVIEC','postgres',None)] or result['schema']!=[('public','pg_database_owner','{pg_database_owner=UC/pg_database_owner,=U/pg_database_owner}')]: raise RuntimeError('ACL changed')
folder=Path(os.environ['LOCALAPPDATA'])/'InternDN'/'backups'; folder.mkdir(parents=True,exist_ok=True)
path=folder/('main_acl_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
with path.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
print('ACL_BASELINE',path,hashlib.sha256(path.read_bytes()).hexdigest())
print('ACL_BASELINE_PASS')
