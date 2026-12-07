from datetime import date
from collections import Counter
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from django.contrib.auth import get_user_model
from apps.catalogs.models import School, Major, Position, Skill
from apps.students.models import StudentProfile, StudentSkill, Preference
from apps.companies.models import CompanyProfile
from apps.schedules.models import StudentWorkPreference
from apps.catalogs.management.commands.seed_catalogs import snapshot, SCHOOLS, MAJORS, POSITIONS, SKILLS

class Command(BaseCommand):
    help = 'Batch 03 approved isolated demo apply.'
    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--verify-rollback', action='store_true')
    def handle(self, *args, **options):
        if sum(bool(options[k]) for k in ('apply','dry_run','verify_rollback')) != 1:
            raise CommandError('Choose exactly one mode.')
        write = options['apply'] or options['verify_rollback']
        db = connections['default']
        cfg = db.settings_dict
        if (db.vendor,cfg['HOST'],str(cfg['PORT']),cfg['NAME'],cfg['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime'):
            raise CommandError('Unsafe configuration.')
        if db.in_atomic_block or not db.get_autocommit():
            raise CommandError('Standalone transaction required.')
        User = get_user_model()
        counts, reused = Counter(), Counter()
        expected = dict(User=65,StudentProfile=50,CompanyProfile=15,StudentSkill=250,Preference=50,StudentWorkPreference=50)
        models = (User,StudentProfile,CompanyProfile,StudentSkill,Preference,StudentWorkPreference)
        keys = {User: ('email',), StudentProfile: ('user',), CompanyProfile: ('user',), StudentSkill: ('student','skill'), Preference: ('student','position','mode','location'), StudentWorkPreference: ('student',)}
        def preview(model, **fields):
            obj = model(**fields)
            key = {k: fields[k] for k in keys[model]}
            existing = None
            if all(not hasattr(v,'pk') or v.pk is not None for v in key.values()):
                existing = model.objects.using('default').filter(**key).first()
            if existing is not None:
                for k,v in fields.items():
                    if k == 'password':
                        if existing.has_usable_password():
                            raise CommandError('Unexpected usable password.')
                    elif getattr(existing,k) != v:
                        raise CommandError('Existing content conflict: '+model.__name__+' '+k)
                reused[model.__name__] += 1
                return existing
            if model is User:
                obj.set_unusable_password()
            if write:
                obj.full_clean()
                obj.save(using='default',force_insert=True)
            else:
                exclude = [f.name for f in model._meta.fields if f.is_relation or f.primary_key or f.name in ('created_at','updated_at')]
                obj.clean_fields(exclude=exclude)
                obj.clean()
            counts[model.__name__] += 1
            return obj
        with transaction.atomic(using='default'):
            with db.cursor() as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE, ' + ('READ WRITE' if write else 'READ ONLY'))
                cur.execute("SELECT current_database(),current_user,inet_server_port(),current_setting('transaction_read_only')")
                if cur.fetchone() != ('interndn_phase6_runtime','interndn_runtime',5433,'off' if write else 'on'):
                    raise CommandError('Unsafe identity.')
                cur.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user')
                if cur.fetchone() != (False,)*5:
                    raise CommandError('Unsafe role.')
                if write:
                    cur.execute('SELECT pg_advisory_xact_lock(7202026)')
            before = snapshot(db)
            sizes = [len(before[m._meta.db_table]) for m in models]
            if sizes not in ([0]*6,list(expected.values())):
                raise CommandError('Unexpected or partial demo baseline.')
            if sum(map(len,before.values())) != 270 + sum(sizes):
                raise CommandError('Unexpected baseline count.')
            if [School.objects.count(),Major.objects.count(),Position.objects.count(),Skill.objects.count()] != [5,15,12,40]:
                raise CommandError('Foundation count mismatch.')
            majors = [Major.objects.get(school__name=s,name=m) for s in SCHOOLS for m in MAJORS]
            positions = [Position.objects.get(field=f,name=n) for f,ns in POSITIONS.items() for n in ns]
            skills = [Skill.objects.get(category=c,name=n) for c,ns in SKILLS.items() for n in ns]
            for i in range(65):
                student = i < 50
                email = f'interndn-demo-{i+1:03d}@example.invalid'
                u = preview(User,email=email,role='STUDENT' if student else 'EMPLOYER',status='ACTIVE',is_active=True,is_staff=False,is_superuser=False,password='!preview-unusable')
                if student:
                    p = preview(StudentProfile,user=u,full_name=f'Sinh viên giả lập {i+1:03d}',major=majors[i%15],year=1+i%4,bio='Dữ liệu giả lập InternDN')
                    for j in range(5):
                        preview(StudentSkill,student=p,skill=skills[(i*5+j)%40],level=1+(i+j)%5)
                    preview(Preference,student=p,position=positions[i%12],mode=('ONSITE','HYBRID','REMOTE')[i%3],location=('Hải Châu','Thanh Khê','Sơn Trà')[i%3])
                    preview(StudentWorkPreference,student=p,max_hours_per_week=16+4*(i%4),available_from=date(2027,1,1),available_to=date(2027,6,30))
                else:
                    preview(CompanyProfile,user=u,name=f'Doanh nghiệp giả lập {i-49:02d}',tax_code=f'DEMO-{i-49:03d}',field='Công nghệ thông tin',address='Địa chỉ giả lập, Đà Nẵng',contact_name='Liên hệ giả lập',contact_email=email,status='PENDING')
            if any(counts[k]+reused[k]!=n for k,n in expected.items()):
                raise CommandError('Plan mismatch.')
            if sum(counts.values()) not in (0,480):
                raise CommandError('Partial demo plan rejected.')
            if write:
                with db.cursor() as cur:
                    cur.execute('SET CONSTRAINTS ALL IMMEDIATE')
            after = snapshot(db)
            targets = {m._meta.db_table:m.__name__ for m in models}
            for table, rows in before.items():
                delta = counts[targets[table]] if write and table in targets else 0
                if not rows.issubset(after[table]) or len(after[table])-len(rows)!=delta:
                    raise CommandError('Unexpected row changes (including signal effects): '+table)
            if options['verify_rollback']:
                transaction.set_rollback(True,using='default')
        if options['verify_rollback']:
            with transaction.atomic(using='default'):
                with db.cursor() as cur:
                    cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                if snapshot(db)!=before:
                    raise CommandError('Rollback snapshot mismatch.')
        self.stdout.write('IDENTITY interndn_phase6_runtime interndn_runtime 5433; SNAPSHOT_SCOPE 40')
        for k in expected:
            self.stdout.write(f'{k} create={counts[k]} reuse={reused[k]}')
        self.stdout.write(f'DEMO_PREVIEW create={sum(counts.values())} reuse={sum(reused.values())} total=480')
        self.stdout.write('ROLLBACK_PASS rows unchanged; sequences may advance' if options['verify_rollback'] else 'APPLY_PASS existing rows preserved; constraints checked' if write else 'DRY_RUN_PASS no writes')
