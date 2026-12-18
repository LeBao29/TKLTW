"""Rollback-only probe. Run via Django shell only after PM execution approval."""
import os, threading, queue, time
from django.conf import settings
from django.db import connections, transaction, DatabaseError
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.test.utils import override_settings
from apps.opportunities.models import Opportunity
from apps.companies.models import CompanyProfile
from apps.opportunities.submission_service import submit_opportunity_for_review
from apps.catalogs.management.commands.seed_catalogs import snapshot


def guard():
    db = connections['default']; c = db.settings_dict
    if os.environ.get('DJANGO_SETTINGS_MODULE') != 'config.postgres_isolated_storage_settings' or (db.vendor,c['HOST'],str(c['PORT']),c['NAME'],c['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime') or db.in_atomic_block or not db.get_autocommit():
        raise RuntimeError('Unsafe configuration')
    with db.cursor() as cur:
        cur.execute('SELECT current_database(),current_user,inet_server_port(),host(inet_server_addr())')
        if cur.fetchone() != ('interndn_phase6_runtime','interndn_runtime',5433,'127.0.0.1'): raise RuntimeError('Unsafe identity')
        cur.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user')
        if cur.fetchone() != (False,)*5: raise RuntimeError('Unsafe role')
    return db


def limits(db):
    with db.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout='2s'")
        cur.execute("SET LOCAL statement_timeout='10s'")
        cur.execute("SET LOCAL idle_in_transaction_session_timeout='30s'")


def run():
    if os.environ.get('INTERNDN_PG_PROBE_APPROVED') != 'ROLLBACK_ONLY': raise RuntimeError('Execution approval required')
    db=guard()
    with transaction.atomic():
        with db.cursor() as cur: cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        before=snapshot(db)
        if sum(map(len,before.values())) != 1368: raise RuntimeError('Baseline mismatch')
        opp=Opportunity.objects.select_related('company__user').filter(status='DRAFT',company__status='PENDING',company__user__email='interndn-demo-051@example.invalid').order_by('pk').first()
        if not opp or opp.company.tax_code!='DEMO-001': raise RuntimeError('Demo target missing')
        oid,cid,uid=opp.pk,opp.company_id,opp.company.user_id
    result=queue.Queue()
    def contender():
        try:
            worker=guard()
            with transaction.atomic():
                limits(worker)
                actor=get_user_model().objects.get(pk=uid)
                try:
                    submit_opportunity_for_review(actor=actor,opportunity_id=oid)
                except DatabaseError as exc:
                    if getattr(exc.__cause__,'sqlstate',None)!='55P03': raise
                    pass
                else: raise RuntimeError('Expected lock timeout')
                finally: transaction.set_rollback(True)
            connections.close_all()
            result.put('LOCK_TIMEOUT_PASS 55P03')
        except BaseException as exc: result.put('FAIL '+repr(exc))
        finally: connections.close_all()
    try:
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            with transaction.atomic():
                limits(db)
                try:
                    # Temporary fixture only, not a legal verification or workflow Apply.
                    if CompanyProfile.objects.filter(pk=cid,status='PENDING',tax_code='DEMO-001').update(status='VERIFIED')!=1: raise RuntimeError('Fixture mismatch')
                    actor=get_user_model().objects.get(pk=uid)
                    submitted=submit_opportunity_for_review(actor=actor,opportunity_id=oid)
                    if submitted.status!='PENDING': raise RuntimeError('Transition failed')
                    try: submit_opportunity_for_review(actor=actor,opportunity_id=oid)
                    except ValidationError as exc:
                        if exc.code!='conflict': raise
                    else: raise RuntimeError('Repeat accepted')
                    t=threading.Thread(target=contender,daemon=True); t.start(); t.join(15)
                    if t.is_alive(): raise RuntimeError('Worker timeout')
                    msg=result.get_nowait(); print(msg)
                    if msg!='LOCK_TIMEOUT_PASS 55P03': raise RuntimeError(msg)
                    print('TRANSITION_AND_REPEAT_PASS')
                finally: transaction.set_rollback(True)
    finally:
        with transaction.atomic():
            with db.cursor() as cur: cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            if snapshot(db)!=before: raise RuntimeError('Snapshot changed')
        print('ROLLBACK_SNAPSHOT_PASS scope=40 rows=1368; independent audit required')

if __name__ == '__main__': run()
