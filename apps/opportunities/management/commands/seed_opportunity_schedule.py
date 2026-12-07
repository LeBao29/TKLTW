from datetime import date
from collections import Counter
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from apps.catalogs.models import Position, Skill
from apps.students.models import StudentProfile
from apps.companies.models import CompanyProfile
from apps.schedules.models import StudentSchedule, Availability, WorkSchedule
from apps.opportunities.models import Opportunity, OpportunityRequirement
from apps.catalogs.management.commands.seed_catalogs import snapshot, POSITIONS, SKILLS

class Command(BaseCommand):
    help = 'Batch 04 isolated apply and rollback rehearsal.'
    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        for mode in ('--dry-run','--apply','--verify-rollback'): group.add_argument(mode, action='store_true')
    def handle(self, *args, **options):
        write = options['apply'] or options['verify_rollback']
        db = connections['default']
        cfg = db.settings_dict
        if (db.vendor,cfg['HOST'],str(cfg['PORT']),cfg['NAME'],cfg['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime') or db.in_atomic_block or not db.get_autocommit():
            raise CommandError('Unsafe configuration.')
        expected = {'StudentSchedule':150,'Availability':100,'Opportunity':50,'OpportunityRequirement':150,'WorkSchedule':100}
        counts, reused = Counter(), Counter()
        models = (StudentSchedule, Availability, Opportunity, OpportunityRequirement, WorkSchedule)
        keys = {StudentSchedule: ('student','weekday','start_time','end_time','valid_from','valid_to'), Availability: ('student','weekday','start_time','end_time','valid_from','valid_to','kind'), Opportunity: ('company','title'), OpportunityRequirement: ('opportunity','skill'), WorkSchedule: ('opportunity','weekday','start_time','end_time','valid_from','valid_to')}
        def plan(model, **fields):
            obj = model(**fields)
            key = {k:fields[k] for k in keys[model]}
            if all(not hasattr(v,'pk') or v.pk is not None for v in key.values()):
                matches = list(model.objects.using('default').filter(**key)[:2])
                if len(matches)>1: raise CommandError('Ambiguous seed key.')
                if matches:
                    existing = matches[0]
                    if any(getattr(existing,k)!=v for k,v in fields.items()): raise CommandError('Existing content conflict: '+model.__name__)
                    reused[model.__name__]+=1
                    return existing
            if model in (StudentSchedule,Availability,WorkSchedule):
                if not (0<=fields['weekday']<=6 and 0<=fields['start_time']<fields['end_time']<=1440 and fields['valid_from']<=fields['valid_to']): raise CommandError('Invalid schedule interval.')
            if write:
                obj.full_clean()
                obj.save(using='default',force_insert=True)
            else:
                exclude = [f.name for f in model._meta.fields if f.primary_key or f.name in ('created_at','updated_at') or (f.is_relation and getattr(obj,f.attname) is None)]
                obj.clean_fields(exclude=exclude)
                obj.clean()
            counts[model.__name__] += 1
            return obj
        with transaction.atomic(using='default'):
            with db.cursor() as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE, '+('READ WRITE' if write else 'READ ONLY'))
                cur.execute("SELECT current_database(),current_user,inet_server_port(),current_setting('transaction_read_only')")
                if cur.fetchone() != ('interndn_phase6_runtime','interndn_runtime',5433,'off' if write else 'on'):
                    raise CommandError('Unsafe identity.')
                cur.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user')
                if cur.fetchone() != (False,)*5: raise CommandError('Unsafe role.')
                if write: cur.execute('SELECT pg_advisory_xact_lock(7202026)')
            before = snapshot(db)
            sizes = [len(before[m._meta.db_table]) for m in models]
            if sizes not in ([0]*5,list(expected.values())) or sum(map(len,before.values())) != 750+sum(sizes): raise CommandError('Unexpected baseline.')
            students = [StudentProfile.objects.get(user__email=f'interndn-demo-{i:03d}@example.invalid') for i in range(1,51)]
            companies = [CompanyProfile.objects.get(user__email=f'interndn-demo-{i:03d}@example.invalid') for i in range(51,66)]
            if any(c.status != 'PENDING' for c in companies): raise CommandError('Company status differs from approved baseline.')
            positions = [Position.objects.get(field=f,name=n) for f,ns in POSITIONS.items() for n in ns]
            skills = [Skill.objects.get(category=c,name=n) for c,ns in SKILLS.items() for n in ns]
            start,end = date(2027,1,4),date(2027,6,30)
            for i,s in enumerate(students):
                for day in (0,2,4):
                    plan(StudentSchedule,student=s,weekday=day,start_time=480,end_time=660,valid_from=start,valid_to=end,subject='Môn học giả lập')
                plan(Availability,student=s,weekday=0,start_time=480 if i%2==0 else 780,end_time=1020,valid_from=start,valid_to=end,kind='FREE')
                plan(Availability,student=s,weekday=2,start_time=780,end_time=1020,valid_from=start,valid_to=end,kind='BUSY' if i%3==0 else 'FREE')
            for i in range(50):
                opp=plan(Opportunity,company=companies[i%15],position=positions[i%12],title=f'InternDN Demo {i+1:03d}',description='Tin học việc giả lập',location=('Hải Châu','Thanh Khê','Sơn Trà')[i%3],mode=('ONSITE','HYBRID','REMOTE')[i%3],slots=3,start_date=start,end_date=end,hours_per_week=8,deadline=date(2027,1,3),status='DRAFT')
                for j in range(3):
                    plan(OpportunityRequirement,opportunity=opp,skill=skills[(i*3+j)%40],min_level=1+j,required=j<2)
                for day in (0,2):
                    plan(WorkSchedule,opportunity=opp,weekday=day,start_time=780,end_time=1020,valid_from=start,valid_to=end,mandatory=True)
            if any(counts[k]+reused[k]!=n for k,n in expected.items()) or sum(counts.values()) not in (0,550): raise CommandError('Plan mismatch or partial seed.')
            if write:
                with db.cursor() as cur: cur.execute('SET CONSTRAINTS ALL IMMEDIATE')
            after = snapshot(db)
            targets = {m._meta.db_table:m.__name__ for m in models}
            if before.keys()!=after.keys(): raise CommandError('Snapshot scope changed.')
            for table, rows in before.items():
                delta = counts[targets[table]] if write and table in targets else 0
                if not rows.issubset(after[table]) or len(after[table])-len(rows)!=delta: raise CommandError('Unexpected row changes: '+table)
            if options['verify_rollback']: transaction.set_rollback(True,using='default')
        if options['verify_rollback']:
            with transaction.atomic(using='default'):
                with db.cursor() as cur: cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                if snapshot(db)!=before: raise CommandError('Rollback snapshot mismatch.')
        self.stdout.write('IDENTITY interndn_phase6_runtime interndn_runtime 5433; SNAPSHOT_SCOPE 40')
        for k in expected: self.stdout.write(f'{k} create={counts[k]} reuse={reused[k]}')
        self.stdout.write('OPPORTUNITY_STATUS DRAFT=50; COMPANY_STATUS PENDING=15')
        self.stdout.write(f'OPPORTUNITY_PREVIEW create={sum(counts.values())} reuse={sum(reused.values())} total=550')
        self.stdout.write('ROLLBACK_PASS rows unchanged; sequences may advance' if options['verify_rollback'] else 'APPLY_PASS existing rows preserved; constraints checked' if write else 'DRY_RUN_PASS no writes')
