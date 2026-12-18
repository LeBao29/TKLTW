from pathlib import Path
import hashlib
import os
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone
from apps.companies.models import CompanyProfile, LegalDocument
from apps.students.models import StudentProfile, StudentCV
from apps.opportunities.models import Opportunity
from apps.catalogs.management.commands.seed_catalogs import snapshot


def pdf(label):
    # Deterministic one-page ASCII PDF, no personal or legal evidence.
    stream = f'BT /F1 18 Tf 50 750 Td (DEMO ONLY - NOT VALID) Tj 0 -30 Td ({label}) Tj ET'.encode('ascii')
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>', b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream']
    out=b'%PDF-1.4\n'; offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(out)); out+=f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n'
    x=len(out); out+=b'xref\n0 6\n0000000000 65535 f \n'
    for off in offsets[1:]: out+=f'{off:010d} 00000 n \n'.encode()
    return out+f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()

class Command(BaseCommand):
    def add_arguments(self, parser):
        modes=parser.add_mutually_exclusive_group(required=True)
        for mode in ('dry-run','apply','verify-rollback'): modes.add_argument('--'+mode,action='store_true')
    def handle(self,*args,**opts):
        db=connections['default']; cfg=db.settings_dict
        if (db.vendor,cfg['HOST'],str(cfg['PORT']),cfg['NAME'],cfg['USER']) != ('postgresql','127.0.0.1','5433','interndn_phase6_runtime','interndn_runtime') or db.in_atomic_block or not db.get_autocommit(): raise CommandError('Unsafe database')
        if settings.SETTINGS_MODULE!='config.postgres_isolated_storage_settings': raise CommandError('Use isolated storage settings')
        root=Path(settings.MEDIA_ROOT).absolute()
        for model in (LegalDocument,StudentCV):
            storage=model._meta.get_field('file').storage
            if not isinstance(storage,FileSystemStorage) or Path(storage.location).absolute()!=root: raise CommandError('Unexpected storage backend')
        User=get_user_model(); through=User.user_permissions.through
        targets={User._meta.db_table:1,through._meta.db_table:2,LegalDocument._meta.db_table:15,StudentCV._meta.db_table:50}
        write=not opts['dry_run']; created=[]; manifest=[]; body_ok=False
        def file_path(name):
            path=root/name
            for part in (path,*path.parents):
                if part.is_symlink() or (hasattr(part,'is_junction') and part.is_junction()): raise CommandError('Storage link rejected')
            if not path.resolve().is_relative_to(root.resolve()): raise CommandError('Unsafe path')
            return path
        def cleanup():
            for path,data in reversed(created):
                if not path.is_file() or path.read_bytes()!=data: raise CommandError('Storage cleanup conflict: '+str(path))
                path.unlink()
        try:
            with transaction.atomic(using='default'):
                with db.cursor() as cur:
                    cur.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE, '+('READ WRITE' if write else 'READ ONLY'))
                    cur.execute("SELECT current_database(),current_user,inet_server_port(),current_setting('transaction_read_only')")
                    if cur.fetchone()!=('interndn_phase6_runtime','interndn_runtime',5433,'off' if write else 'on'): raise CommandError('Unsafe identity')
                    cur.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user')
                    if cur.fetchone()!=(False,)*5: raise CommandError('Unsafe role')
                    if write: cur.execute('SELECT pg_advisory_xact_lock(7202026)')
                before=snapshot(db); total=sum(map(len,before.values())); reuse=total==1368
                if total not in (1300,1368) or [len(before[t]) for t in targets]!=([66,2,15,50] if reuse else [65,0,0,0]): raise CommandError('Unexpected baseline')
                students=[StudentProfile.objects.get(user__email=f'interndn-demo-{i:03d}@example.invalid',user__role='STUDENT',user__status='ACTIVE',user__is_active=True) for i in range(1,51)]
                companies=[CompanyProfile.objects.get(user__email=f'interndn-demo-{i:03d}@example.invalid',user__role='EMPLOYER',user__status='ACTIVE',user__is_active=True,status='PENDING',tax_code=f'DEMO-{i-50:03d}') for i in range(51,66)]
                if CompanyProfile.objects.count()!=15 or StudentProfile.objects.count()!=50 or Opportunity.objects.count()!=50 or Opportunity.objects.exclude(status='DRAFT').exists(): raise CommandError('Status baseline mismatch')
                perms=[Permission.objects.get(content_type__app_label='moderation',codename=c) for c in ('verify_company','review_opportunity')]
                fields=dict(email='interndn-demo-admin@example.invalid',role='ADMIN',status='ACTIVE',is_active=True,is_staff=True,is_superuser=False)
                if reuse:
                    admin=User.objects.get(email=fields['email'])
                    if any(getattr(admin,k)!=v for k,v in fields.items()) or admin.has_usable_password() or not admin.verified_at or admin.groups.exists() or set(admin.user_permissions.values_list('pk',flat=True))!={p.pk for p in perms}: raise CommandError('Admin conflict')
                else:
                    if User.objects.filter(role='ADMIN').exists(): raise CommandError('Unexpected admin')
                    admin=User(**fields,verified_at=timezone.now()); admin.set_unusable_password(); admin.full_clean()
                    if write:
                        admin.save(force_insert=True); admin.user_permissions.add(*perms)
                        if admin.groups.exists() or set(admin.user_permissions.values_list('pk',flat=True))!={p.pk for p in perms}: raise CommandError('Permission mismatch')
                def item(model, fields, label):
                    name=fields['file']; path=file_path(name); data=pdf(label)
                    manifest.append((name,hashlib.sha256(data).hexdigest()))
                    if reuse:
                        obj=model.objects.get(file=name)
                        if any(str(getattr(obj,k))!=str(v) if k=='file' else getattr(obj,k)!=v for k,v in fields.items()) or not path.is_file() or path.read_bytes()!=data: raise CommandError('Existing row/file conflict: '+name)
                        obj.full_clean()
                    else:
                        if path.exists(): raise CommandError('Existing storage conflict: '+name)
                        obj=model(**fields); obj.full_clean()
                        if write:
                            path.parent.mkdir(parents=True,exist_ok=True); path=file_path(name)
                            with path.open('xb') as f:
                                created.append((path,data)); f.write(data); f.flush(); os.fsync(f.fileno())
                            if path.read_bytes()!=data: raise CommandError('File integrity mismatch')
                            obj.save(force_insert=True)
                for i,c in enumerate(companies,1): item(LegalDocument,dict(company=c,license_no=f'DEMO-LICENSE-{i:03d}',file=f'private/legal/interndn-demo/company-{i:03d}.pdf',status='PENDING',reviewed_by=None,reviewed_at=None),f'Fictional company {i:03d}')
                for i,s in enumerate(students,1): item(StudentCV,dict(student=s,title=f'CV gia lap {i:03d}',file=f'private/cv/interndn-demo/student-{i:03d}.pdf',is_current=True),f'Fictional student {i:03d}')
                if write:
                    with db.cursor() as cur: cur.execute('SET CONSTRAINTS ALL IMMEDIATE')
                after=snapshot(db)
                for table,rows in before.items():
                    delta=targets.get(table,0) if write and not reuse else 0
                    if not rows.issubset(after[table]) or len(after[table])-len(rows)!=delta: raise CommandError('Unexpected row change: '+table)
                if opts['verify_rollback']: transaction.set_rollback(True)
                body_ok=True
        except Exception:
            # A commit failure may have an ambiguous outcome; retain files for reconciliation.
            if not body_ok: cleanup()
            raise
        if opts['verify_rollback']:
            cleanup()
            with transaction.atomic():
                with db.cursor() as cur: cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                if snapshot(db)!=before: raise CommandError('Rollback snapshot mismatch')
            if any(path.exists() for path,_ in created): raise CommandError('Rollback file mismatch')
        self.stdout.write(f'IDENTITY interndn_phase6_runtime interndn_runtime 5433; SNAPSHOT_SCOPE 40')
        self.stdout.write(f'PLAN create={0 if reuse else 68} reuse={68 if reuse else 0} total=68; PDF=65')
        for name,digest in manifest: self.stdout.write(f'PDF|{name}|{digest}')
        self.stdout.write('ROLLBACK_PASS rows and created files removed; sequences may advance' if opts['verify_rollback'] else 'APPLY_PASS rows and files verified' if write else 'DRY_RUN_PASS no writes')
