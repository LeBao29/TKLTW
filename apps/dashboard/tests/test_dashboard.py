from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User, UserRole, UserStatus
from apps.dashboard import services


@override_settings(
    AUTHENTICATION_BACKENDS=["apps.accounts.backends.EmailOrPhoneBackend"],
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class DashboardStatisticsTests(TestCase):
    def setUp(self):
        User.objects.create_user("sv1@interndn.vn", "Pass12345", role=UserRole.STUDENT, status=UserStatus.ACTIVE, verified_at=timezone.now())
        User.objects.create_user("dn1@interndn.vn", "Pass12345", role=UserRole.EMPLOYER, status=UserStatus.PENDING)

    def test_md091_user_statistics_and_md093_exports(self):
        metrics = services.get_overview_metrics()
        self.assertEqual(metrics["student_count"], 1)
        self.assertEqual(metrics["employer_count"], 1)

        csv_name, csv_bytes = services.export_statistics_csv("users")
        self.assertEqual(csv_name, "Thong_ke_nguoi_dung.csv")
        self.assertIn("Sinh viên", csv_bytes.decode("utf-8"))

        xlsx_name, xlsx_bytes = services.export_statistics_xlsx("users")
        self.assertEqual(xlsx_name, "Thong_ke_nguoi_dung.xlsx")
        self.assertGreater(len(xlsx_bytes), 500)
