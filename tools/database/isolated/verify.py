from django.db import connection, transaction, DatabaseError
from django.contrib.auth import get_user_model
from apps.moderation.models import AuditLog
from psycopg import sql
from uuid import uuid4

def require(value, message):
    if not value:
        raise RuntimeError(message)

history = ['applications_applicationhistory','moderation_auditlog','moderation_moderationrecord','moderation_reportreply']
with connection.cursor() as c:
    c.execute('SELECT current_database(), session_user, current_user, inet_server_port()')
    identity = c.fetchone()
    print('IDENTITY', identity)
    require(identity[:3] == ('interndn_phase6_runtime','interndn_runtime','interndn_runtime'), 'Wrong identity')
    c.execute('SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolinherit, rolcanlogin FROM pg_roles WHERE rolname=current_user')
    require(c.fetchone() == (False,False,False,False,False,False,True), 'Role flags')
    c.execute("SELECT has_schema_privilege(current_user,'public','CREATE'), has_database_privilege(current_user,current_database(),'CREATE'), has_table_privilege(current_user,'public.django_migrations','SELECT')")
    require(c.fetchone() == (False,False,False), 'DDL or migration access')
    c.execute('SELECT count(*) FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user)')
    require(c.fetchone()[0] == 0, 'Unexpected membership')
    for t in history:
        c.execute("SELECT has_table_privilege(current_user,%s,'SELECT'),has_table_privilege(current_user,%s,'INSERT'),has_table_privilege(current_user,%s,'UPDATE'),has_table_privilege(current_user,%s,'DELETE'),has_table_privilege(current_user,%s,'TRUNCATE'),pg_has_role(current_user,relowner,'MEMBER') FROM pg_class WHERE oid=%s::regclass", ['public.'+t]*6)
        require(c.fetchone() == (True,True,False,False,False,False), 'ACL '+t)
        print('ACL PASS',t)

def denied(statement):
    try:
        with transaction.atomic(), connection.cursor() as c:
            c.execute(statement)
    except DatabaseError as e:
        require(getattr(e.__cause__,'sqlstate',None)=='42501', str(e))
    else:
        raise RuntimeError('Unexpected permission: '+str(statement))

with transaction.atomic():
    with connection.cursor() as c:
        c.execute("SET LOCAL interndn.history_maintenance = 'on'")
    user = get_user_model().objects.create_user(email=uuid4().hex+'@example.invalid', role='STUDENT')
    user.is_active=False
    user.save(update_fields=['is_active'])
    user.refresh_from_db()
    require(not user.is_active,'Runtime update')
    row=AuditLog.objects.create(actor=user,action='RUNTIME_VALIDATION')
    row.refresh_from_db()
    for t in history:
        ident=sql.Identifier('public',t)
        for stmt in ['UPDATE {} SET id=id WHERE false','DELETE FROM {} WHERE false','TRUNCATE {}','ALTER TABLE {} DISABLE TRIGGER interndn_history_row']:
            denied(sql.SQL(stmt).format(ident))
        print('DENIAL PASS',t)
    denied('UPDATE public.moderation_auditlog SET actor_id=NULL')
    denied('CREATE TABLE public.runtime_forbidden(id integer)')
    transaction.set_rollback(True)
print('RUNTIME LOGIN VALIDATION PASS (fixture rolled back; sequences may advance)')
