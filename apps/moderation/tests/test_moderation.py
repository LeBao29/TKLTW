from pathlib import Path
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User, UserRole, UserStatus
from apps.moderation import services
from apps.moderation.models import AuditLog, Report, ReportStatus

STUB_TEMPLATES = Path(__file__).resolve().parent / "templates"


@override_settings(
    AUTHENTICATION_BACKENDS=["apps.accounts.backends.EmailOrPhoneBackend"],
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class ModerationServiceTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            "admin@interndn.vn",
            "AdminPass123",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_staff=True,
            is_superuser=True,
            verified_at=timezone.now(),
        )
        self.student = User.objects.create_user(
            "sv@interndn.vn",
            "StudentPass123",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
            verified_at=timezone.now(),
        )
        self.employer = User.objects.create_user(
            "hr@company.vn",
            "CompanyPass123",
            role=UserRole.EMPLOYER,
            status=UserStatus.ACTIVE,
            verified_at=timezone.now(),
        )

    def test_md075_lock_and_unlock_student_account(self):
        # Khóa tài khoản thiếu lý do -> lỗi
        with self.assertRaises(ValidationError):
            services.toggle_user_lock(actor=self.admin, target_user=self.student, lock=True, reason="")

        # Khóa hợp lệ -> ghi AuditLog & vô hiệu hóa đăng nhập
        locked = services.toggle_user_lock(
            actor=self.admin,
            target_user=self.student,
            lock=True,
            reason="Vi phạm nội quy đăng tải thông tin giả mạo",
        )
        self.assertEqual(locked.status, UserStatus.LOCKED)
        self.assertFalse(locked.is_active)
        self.assertTrue(AuditLog.objects.filter(action="LOCK_USER", target_id=self.student.pk).exists())

        # Mở khóa hợp lệ
        unlocked = services.toggle_user_lock(
            actor=self.admin,
            target_user=self.student,
            lock=False,
            reason="Đã giải trình và khắc phục",
        )
        self.assertEqual(unlocked.status, UserStatus.ACTIVE)
        self.assertTrue(unlocked.is_active)
        self.assertTrue(AuditLog.objects.filter(action="UNLOCK_USER", target_id=self.student.pk).exists())

    def test_non_admin_cannot_lock_user(self):
        with self.assertRaises(PermissionDenied):
            services.toggle_user_lock(
                actor=self.student,
                target_user=self.employer,
                lock=True,
                reason="Thử vượt quyền",
            )

    def test_md081_and_md082_admin_creation_and_permissions(self):
        sub_admin = services.create_admin_account(
            actor=self.admin,
            email="mod@interndn.vn",
            password="ModPassword123",
            is_superuser=False,
        )
        self.assertEqual(sub_admin.role, UserRole.ADMIN)
        self.assertFalse(sub_admin.is_superuser)

        # Chống tự nâng quyền
        with self.assertRaises(ValidationError):
            services.update_user_permissions(actor=sub_admin, target_user=sub_admin, group_ids=[], permission_ids=[])

        grp = Group.objects.create(name="ContentModerator")
        services.update_user_permissions(
            actor=self.admin,
            target_user=sub_admin,
            group_ids=[grp.id],
            permission_ids=[],
        )
        self.assertIn(grp, sub_admin.groups.all())

    def test_md077_md086_md087_report_lifecycle(self):
        evidence = SimpleUploadedFile("proof.pdf", b"%PDF-1.4 test content", content_type="application/pdf")
        report = services.submit_report(
            reporter=self.student,
            title="Doanh nghiệp thu phí giữ chỗ trái quy định",
            reason="Yêu cầu chuyển khoản 500k trước khi phỏng vấn",
            target_user=self.employer,
            evidence=evidence,
        )
        self.assertEqual(report.status, ReportStatus.OPEN)

        resolved = services.resolve_report(
            actor=self.admin,
            report=report,
            status=ReportStatus.RESOLVED,
            resolution="Đã xác minh vi phạm và khóa tài khoản doanh nghiệp liên quan.",
        )
        self.assertEqual(resolved.status, ReportStatus.RESOLVED)
        self.assertIsNotNone(resolved.resolved_at)
        self.assertTrue(AuditLog.objects.filter(action="REPORT_RESOLVED", target_id=report.pk).exists())
