from pathlib import Path
import hashlib
import inspect
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from apps.accounts.admin_services import require_permission, AdminActionError
from apps.accounts.validators import validate_tax_code
from apps.companies.models import CompanyProfile, LegalDocument
from apps.students.models import StudentCV
from apps.opportunities.models import Opportunity
from apps.moderation.services import latest_legal_document, _file_ok, review_company
from apps.moderation.opportunity_services import completeness_problems, review_opportunity, public_queryset
from apps.catalogs.management.commands.seed_catalogs import snapshot
from apps.companies.management.commands.seed_workflow_prerequisites import pdf

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', required=True)
    def handle(self, *args, **opts):
        db=connections['default']; cfg=db.settings_dict
        if (db.vendor,cfg['HOST'],str(cfg['PORT']),cfg['NAME'],cfg['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime') or db.in_atomic_block or not db.get_autocommit() or settings.SETTINGS_MODULE!='config.postgres_isolated_storage_settings':
            raise CommandError('Unsafe configuration')
        with transaction.atomic():
            with db.cursor() as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                cur.execute("SELECT current_database(),current_user,inet_server_port(),current_setting('transaction_read_only')")
                if cur.fetchone()!=('interndn_phase6_runtime','interndn_runtime',5433,'on'): raise CommandError('Unsafe identity')
                cur.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user')
                if cur.fetchone()!=(False,)*5: raise CommandError('Unsafe role')
            before=snapshot(db)
            if sum(map(len,before.values()))!=1368: raise CommandError('Baseline mismatch')
            User=get_user_model(); admin=User.objects.get(email='interndn-demo-admin@example.invalid',role='ADMIN',status='ACTIVE',is_active=True,is_staff=True,is_superuser=False)
            perms={'moderation.verify_company','moderation.review_opportunity'}
            if admin.has_usable_password() or admin.groups.exists() or admin.get_all_permissions()!=perms: raise CommandError('Admin mismatch')
            for perm in sorted(perms): require_permission(admin,perm)
            student=User.objects.get(email='interndn-demo-001@example.invalid')
            for perm in sorted(perms):
                try: require_permission(student,perm)
                except AdminActionError: pass
                else: raise CommandError('Unauthorized permission')
            self.stdout.write('ADMIN_PERMISSION_PASS; STUDENT_DENIAL_PASS')
            root=Path(settings.MEDIA_ROOT).resolve(); expected={}; invalid=0
            def check_file(obj,name,label):
                if obj.file.name!=name or not _file_ok(obj.file): raise CommandError('File mismatch '+name)
                path=root/name
                if not path.resolve().is_relative_to(root) or any(x.is_symlink() or (hasattr(x,'is_junction') and x.is_junction()) for x in (path,*path.parents)): raise CommandError('Unsafe file path')
                with obj.file.open('rb') as f: data=f.read()
                if data!=pdf(label): raise CommandError('PDF mismatch '+name)
                expected[name]=hashlib.sha256(data).hexdigest()
            if CompanyProfile.objects.count()!=15 or LegalDocument.objects.count()!=15 or StudentCV.objects.count()!=50 or Opportunity.objects.count()!=50: raise CommandError('Unexpected counts')
            for i in range(1,16):
                c=CompanyProfile.objects.get(user__email=f'interndn-demo-{i+50:03d}@example.invalid',status='PENDING',tax_code=f'DEMO-{i:03d}',user__status='ACTIVE',user__is_active=True)
                try: validate_tax_code(c.tax_code)
                except ValidationError: invalid+=1
                d=latest_legal_document(c)
                if d is None or d.status!='PENDING' or d.reviewed_by_id is not None or d.reviewed_at is not None: raise CommandError('Legal baseline mismatch')
                check_file(d,f'private/legal/interndn-demo/company-{i:03d}.pdf',f'Fictional company {i:03d}')
            for i in range(1,51):
                cv=StudentCV.objects.get(student__user__email=f'interndn-demo-{i:03d}@example.invalid',is_current=True)
                check_file(cv,f'private/cv/interndn-demo/student-{i:03d}.pdf',f'Fictional student {i:03d}')
            actual={x.relative_to(root).as_posix() for x in root.rglob('*') if x.is_file()}
            if actual!=set(expected): raise CommandError('Storage inventory mismatch')
            for name,digest in sorted(expected.items()): self.stdout.write(f'PDF|{name}|{digest}')
            problems=0
            for opp in Opportunity.objects.select_related('company__user').order_by('pk'):
                if opp.status!='DRAFT': raise CommandError('Opportunity status mismatch')
                issues=completeness_problems(opp)
                other=[x for x in issues if x!='Doanh nghiệp chưa được xác thực.']
                if other: self.stdout.write(f'OPPORTUNITY_BLOCKER|{opp.pk}|{other}'); problems+=1
            if public_queryset().exists(): raise CommandError('Unexpected public opportunity')
            for fn in (review_company,review_opportunity,require_permission,validate_tax_code,completeness_problems):
                self.stdout.write(f'SERVICE|{fn.__module__}.{fn.__name__}|{hashlib.sha256(inspect.getsource(fn).encode()).hexdigest()}')
            if snapshot(db)!=before: raise CommandError('Snapshot mismatch')
            self.stdout.write(f'PLAN companies=15 opportunities=50 invalid_tax_code={invalid} other_incomplete_opportunities={problems} PDF=65')
            self.stdout.write('BLOCKED: tax-code approval and employer submission service verification required; no transition invoked')
        self.stdout.write('DRY_RUN_PASS no writes; apply unavailable; workflow not ready')
