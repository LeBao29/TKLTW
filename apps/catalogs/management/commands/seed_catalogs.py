from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from django.core.exceptions import ValidationError
from apps.catalogs.models import School, Major, Position, Skill

# Illustrative catalog, not an official list of academic programs.
SCHOOLS = ('Trường Đại học Bách khoa - Đại học Đà Nẵng', 'Trường Đại học Sư phạm Kỹ thuật - Đại học Đà Nẵng', 'Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn', 'Trường Đại học Duy Tân', 'Trường Đại học FPT - Đà Nẵng')
MAJORS = ('Công nghệ thông tin', 'Kỹ thuật phần mềm', 'Khoa học máy tính')
POSITIONS = {'Phát triển phần mềm': ('Frontend Developer', 'Backend Developer', 'Fullstack Developer', 'Mobile Developer', 'Software Tester', 'UI/UX Designer'), 'Dữ liệu và hạ tầng': ('Data Analyst', 'Data Engineer', 'AI Engineer', 'DevOps Engineer', 'IT Support', 'Cybersecurity Analyst')}
SKILLS = {'Ngôn ngữ': ('Python','Java','JavaScript','TypeScript','C','C++','C#','PHP'), 'Web': ('HTML','CSS','Bootstrap','React','Vue.js','Django','Node.js','REST API'), 'Cơ sở dữ liệu': ('SQL','PostgreSQL','MySQL','SQLite','MongoDB','Database Design','Redis','ORM'), 'Công cụ': ('Git','GitHub','Linux','Docker','CI/CD','Postman','Unit Testing','Agile'), 'Dữ liệu và thiết kế': ('Pandas','NumPy','Machine Learning','Data Visualization','Figma','UI/UX','Networking','Information Security')}


CATALOGS = {m._meta.db_table for m in (School, Major, Position, Skill)}

def snapshot(db):
    # Read exactly the 40 runtime-visible tables; migrations are audited independently.
    with db.cursor() as cur:
        cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
        tables = [r[0] for r in cur.fetchall()]
        if len(tables) != 41 or not CATALOGS.issubset(tables):
            raise CommandError('Unexpected table inventory.')
        if 'django_migrations' not in tables:
            raise CommandError('Missing migration table.')
        cur.execute("SELECT has_table_privilege(current_user,'public.django_migrations','SELECT')")
        if cur.fetchone() != (False,):
            raise CommandError('Unexpected migration table privilege.')
        result = {}
        for table in tables:
            if table == 'django_migrations':
                continue
            cur.execute("SELECT has_table_privilege(current_user,%s,'SELECT')", ['public.' + table])
            if cur.fetchone() != (True,):
                raise CommandError('Unexpected missing SELECT: ' + table)
            cur.execute('SELECT to_jsonb(t)::text FROM public.' + db.ops.quote_name(table) + ' AS t')
            rows = cur.fetchall()
            result[table] = {r[0] for r in rows}
            if len(result[table]) != len(rows):
                raise CommandError('Duplicate row representation: ' + table)
        return result

class Command(BaseCommand):
    help = 'Foundation catalog preview and approved isolated apply.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--verify-rollback', action='store_true')

    def handle(self, *args, **options):
        apply = options['apply']
        rollback = options['verify_rollback']
        if sum(bool(options[k]) for k in ('apply','dry_run','verify_rollback')) > 1:
            raise CommandError('Choose one mode.')
        write = apply or rollback
        db = connections['default']
        cfg = db.settings_dict
        if (db.vendor, cfg['HOST'], str(cfg['PORT']), cfg['NAME'], cfg['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime'):
            raise CommandError('Unsafe database configuration.')
        if db.in_atomic_block or not db.get_autocommit():
            raise CommandError('Expected standalone transaction.')
        counts = {'create': 0, 'reuse': 0}
        def inspect(model, key, defaults=None):
            defaults = defaults or {}
            qs = model.objects.using('default')
            obj = qs.filter(**key).first()
            if obj is not None:
                if any(getattr(obj, k) != v for k,v in defaults.items()):
                    raise CommandError(f'Existing content conflict: {model.__name__} {key}')
                counts['reuse'] += 1
                return obj
            obj = model(**key, **defaults)
            obj.full_clean()
            counts['create'] += 1
            if write:
                obj.save(using='default', force_insert=True)
                return obj
            return None
        try:
            with transaction.atomic(using='default'):
                with db.cursor() as cur:
                    cur.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE, ' + ('READ WRITE' if write else 'READ ONLY'))
                    cur.execute("SELECT current_database(), current_user, inet_server_port(), current_setting('transaction_read_only')")
                    if cur.fetchone() != ('interndn_phase6_runtime','interndn_runtime',5433,'off' if write else 'on'):
                        raise CommandError('Unsafe actual database identity.')
                    cur.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls FROM pg_roles WHERE rolname=current_user")
                    if cur.fetchone() != (False,)*5:
                        raise CommandError('Unexpected runtime role privileges.')
                    for model in (School, Major, Position, Skill):
                        cur.execute("SELECT has_table_privilege(current_user,%s,'SELECT'), has_table_privilege(current_user,%s,'INSERT')", [model._meta.db_table]*2)
                        if cur.fetchone() != (True,True):
                            raise CommandError('Missing catalog SELECT/INSERT privilege.')
                if write:
                    with db.cursor() as cur:
                        cur.execute("SELECT pg_advisory_xact_lock(7202026)")
                before = snapshot(db)
                for name in SCHOOLS:
                    school = inspect(School, {'name':name}, {'address':''})
                    for major in MAJORS:
                        if school is None:
                            # Parent does not exist yet: validate scalar field, not a fictitious FK.
                            Major._meta.get_field('name').clean(major, None)
                            counts['create'] += 1
                        else:
                            inspect(Major, {'school':school,'name':major})
                for field, names in POSITIONS.items():
                    for name in names:
                        inspect(Position, {'field':field,'name':name})
                for category, names in SKILLS.items():
                    for name in names:
                        inspect(Skill, {'category':category,'name':name})
                if sum(counts.values()) != 72:
                    raise CommandError('Dataset count mismatch.')
                after = snapshot(db)
                for table, rows in before.items():
                    if not rows.issubset(after[table]):
                        raise CommandError('Existing rows changed: ' + table)
                    if table not in CATALOGS and rows != after[table]:
                        raise CommandError('Unexpected non-catalog change: ' + table)
                delta = sum(len(after[t])-len(before[t]) for t in CATALOGS)
                if delta != (counts['create'] if write else 0):
                    raise CommandError('Unexpected row delta.')
                if rollback:
                    if counts['create'] != 72:
                        raise CommandError('Rollback rehearsal requires empty target dataset.')
                    transaction.set_rollback(True, using='default')
        except ValidationError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write('IDENTITY interndn_phase6_runtime interndn_runtime 5433; SNAPSHOT_SCOPE 40')
        self.stdout.write(f'FOUNDATION_PREVIEW create={counts["create"]} reuse={counts["reuse"]} total=72')
        if rollback:
            with transaction.atomic(using='default'):
                with db.cursor() as cur:
                    cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                if snapshot(db) != before:
                    raise CommandError('Rollback verification mismatch.')
            self.stdout.write('ROLLBACK_PASS rows unchanged; sequences may advance')
        elif apply:
            self.stdout.write('APPLY_PASS existing rows preserved')
        else:
            self.stdout.write('DRY_RUN_PASS no writes')
