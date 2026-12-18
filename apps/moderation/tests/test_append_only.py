from django.db import connection, transaction, DatabaseError
from django.test import skipUnlessDBFeature
from unittest import skipUnless
from apps.moderation.tests.helpers import ModerationTestCase
from apps.moderation.models import AuditLog, ModerationRecord, Report, ReportReply
from apps.applications.models import Application, ApplicationHistory

@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL trigger tests')
class AppendOnlyPostgresTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.assertEqual(connection.settings_dict['NAME'], 'interndn_phase6_test')
        self.user, student = self.make_student()
        opp = self.make_ready_opportunity()
        app = Application.objects.create(student=student, opportunity=opp)
        report = Report.objects.create(reporter=self.user,target_opportunity=opp,title='test',reason='test')
        self.rows = [ApplicationHistory.objects.create(application=app,actor=self.user,to_status='SUBMITTED'), AuditLog.objects.create(actor=self.user,action='TEST'), ModerationRecord.objects.create(opportunity=opp,actor=self.user,report=report,kind='REVIEW',outcome='APPROVED',from_status='PENDING',to_status='PUBLISHED'), ReportReply.objects.create(report=report,author=self.user,body='test')]
    def rejected(self, sql, params=()):
        with self.assertRaises(DatabaseError) as ctx:
            with transaction.atomic(), connection.cursor() as c:
                c.execute(sql,params)
        self.assertEqual(getattr(ctx.exception.__cause__,'sqlstate',None),'55000')
    def test_update_delete_truncate_blocked(self):
        # Resolve pending deferred FK checks before attempting TRUNCATE.
        with connection.cursor() as c:
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")
        for row in self.rows:
            t=row._meta.db_table
            for sql,params in [(f'UPDATE {t} SET id=id WHERE id=%s',[row.pk]),(f'DELETE FROM {t} WHERE id=%s',[row.pk]),(f'TRUNCATE {t} CASCADE',[])]:
                with self.subTest(sql=sql): self.rejected(sql,params)
    def test_null_without_maintenance_blocked(self):
        for row,col in zip(self.rows[1:],['actor_id','actor_id','author_id']):
            self.rejected(f'UPDATE {row._meta.db_table} SET {col}=NULL WHERE id=%s',[row.pk])
        self.rejected('UPDATE moderation_moderationrecord SET report_id=NULL WHERE id=%s',[self.rows[2].pk])
    def test_owner_maintenance_only_null(self):
        with connection.cursor() as c:
            c.execute("SET LOCAL interndn.history_maintenance = 'on'")
            for row,col in zip(self.rows[1:],['actor_id','actor_id','author_id']):
                c.execute(f'UPDATE {row._meta.db_table} SET {col}=NULL WHERE id=%s',[row.pk])
                row.refresh_from_db(); self.assertIsNone(getattr(row,col))
            c.execute('UPDATE moderation_moderationrecord SET report_id=NULL WHERE id=%s',[self.rows[2].pk])
            self.rows[2].refresh_from_db()
            self.assertIsNone(self.rows[2].report_id)
            self.rejected('UPDATE moderation_auditlog SET action=%s WHERE id=%s',['CHANGED',self.rows[1].pk])
            self.rejected('DELETE FROM moderation_auditlog WHERE id=%s',[self.rows[1].pk])
            self.rejected('UPDATE applications_applicationhistory SET id=id WHERE id=%s',[self.rows[0].pk])
            c.execute("SET LOCAL interndn.history_maintenance = 'off'")

    def test_runtime_role_privileges(self):
        # Role and grants are transactional and rolled back by Django TestCase.
        from uuid import uuid4
        from psycopg import sql
        role = 'interndn_fr06_' + uuid4().hex
        ident = sql.Identifier(role)
        tables = [r._meta.db_table for r in self.rows]
        with connection.cursor() as c:
            c.execute("SELECT current_database(), current_user")
            db, owner = c.fetchone()
            self.assertEqual(db, 'interndn_phase6_test')
            c.execute(sql.SQL('CREATE ROLE {} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT').format(ident))
            c.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(ident))
            c.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'django_migrations'")
            for table, in c.fetchall():
                c.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON public.{} TO {}').format(sql.Identifier(table), ident))
            c.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(ident))
            for t in tables:
                c.execute(sql.SQL('REVOKE UPDATE, DELETE, TRUNCATE ON public.{} FROM {}').format(sql.Identifier(t), ident))
            c.execute(sql.SQL('SET LOCAL ROLE {}').format(ident))
            try:
                c.execute('SELECT current_user, session_user')
                self.assertEqual(c.fetchone()[0], role)
                c.execute("SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls FROM pg_roles WHERE rolname=current_user")
                self.assertEqual(c.fetchone(), (False, False, False, False))
                c.execute("SELECT has_schema_privilege(current_user,'public','CREATE')")
                self.assertFalse(c.fetchone()[0])
                c.execute("SET LOCAL interndn.history_maintenance = 'on'")
                for row in self.rows:
                    t = row._meta.db_table
                    c.execute("SELECT has_table_privilege(current_user,%s,'SELECT'), has_table_privilege(current_user,%s,'INSERT'), has_table_privilege(current_user,%s,'UPDATE'), has_table_privilege(current_user,%s,'DELETE'), has_table_privilege(current_user,%s,'TRUNCATE')", [t]*5)
                    self.assertEqual(c.fetchone(), (True, True, False, False, False))
                    c.execute("SELECT pg_has_role(current_user, relowner, 'MEMBER') FROM pg_class WHERE oid=%s::regclass",[t])
                    self.assertFalse(c.fetchone()[0])
                    row.refresh_from_db()
                    old_pk = row.pk
                    row.pk = None
                    row._state.adding = True
                    row.save(force_insert=True)
                    self.assertNotEqual(row.pk, old_pk)
                    for statement in [f'UPDATE {t} SET id=id WHERE id=%s', f'DELETE FROM {t} WHERE id=%s', f'TRUNCATE {t}', f'ALTER TABLE {t} DISABLE TRIGGER interndn_history_row']:
                        with self.subTest(statement=statement):
                            with self.assertRaises(DatabaseError) as ctx:
                                with transaction.atomic(), connection.cursor() as inner:
                                    inner.execute(statement, [old_pk] if '%s' in statement else [])
                            self.assertEqual(getattr(ctx.exception.__cause__, 'sqlstate', None), '42501')
                for t,col in [('moderation_auditlog','actor_id'),('moderation_moderationrecord','actor_id'),('moderation_moderationrecord','report_id'),('moderation_reportreply','author_id')]:
                    with self.assertRaises(DatabaseError) as ctx:
                        with transaction.atomic(), connection.cursor() as inner:
                            inner.execute(f'UPDATE {t} SET {col}=NULL')
                    self.assertEqual(getattr(ctx.exception.__cause__, 'sqlstate', None), '42501')
            finally:
                c.execute('RESET ROLE')
                c.execute("SET LOCAL interndn.history_maintenance = 'off'")
