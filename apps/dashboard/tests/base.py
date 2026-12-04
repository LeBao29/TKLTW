from datetime import date, datetime, timezone as dt_timezone
from unittest import mock

from django.apps import apps

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.tests.base import PASSWORD  # noqa: F401
from apps.dashboard import periods
from apps.moderation.tests.helpers import ModerationTestCase

TODAY = date(2026, 12, 4)  # thứ Sáu
RANGE = periods.DateRange(date(2026, 12, 1), date(2026, 12, 7))  # Thứ Ba → Thứ Hai


def utc(y, m, d, h=0, mi=0, s=0):
    return datetime(y, m, d, h, mi, s, tzinfo=dt_timezone.utc)


class DashboardTestCase(ModerationTestCase):
    """Cố định "hôm nay" theo giờ VN để kết quả không phụ thuộc ngày chạy test."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch("apps.dashboard.periods.today_vn", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)

    def stats_admin(self, email="tk@example.com", codes=("dashboard.view_statistics", "dashboard.export_statistics")):
        return self.make_admin(email, codes=list(codes))

    def mk_user(self, email, role=UserRole.STUDENT, status=UserStatus.ACTIVE, created=None, verified=None, last_login=None):
        user = self.make_user(email, role=role, status=status)
        fields = {k: v for k, v in dict(created_at=created, verified_at=verified, last_login=last_login).items() if v}
        if fields:
            User.objects.filter(pk=user.pk).update(**fields)
        return User.objects.get(pk=user.pk)

    def set_fields(self, obj, **fields):
        type(obj).objects.filter(pk=obj.pk).update(**fields)
        return type(obj).objects.get(pk=obj.pk)

    def audit(self, action, target, created):
        model = apps.get_model("moderation", "AuditLog")
        model.objects.create(action=action, target_type="accounts.User", target_id=target.pk, created_at=created)

    def profile(self, user, name="Sinh viên", year=None):
        return apps.get_model("students", "StudentProfile").objects.create(user=user, full_name=name, year=year)

    def company_profile(self, user, status="VERIFIED", name="Công ty", tax="0123456789"):
        return apps.get_model("companies", "CompanyProfile").objects.create(
            user=user, name=name, tax_code=tax, field="PM", address="ĐN", contact_name="A", status=status)

    def table(self, report, key):
        return next(t for t in report.tables if t.key == key)

    def kpis(self, report):
        return {label: value for label, value in self.table(report, "overview").rows}
