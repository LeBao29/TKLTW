import itertools
import shutil
import tempfile
from datetime import time, timedelta

from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import UserRole, UserStatus
from apps.accounts.tests.base import AccountsTestCase

NOTIFICATIONS = []
_COUNTER = itertools.count(1)
PDF = b"%PDF-1.4\n% test evidence\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def record_notification(**kwargs):
    NOTIFICATIONS.append(kwargs)


def pdf(name="proof.pdf"):
    return SimpleUploadedFile(name, PDF, content_type="application/pdf")


class ModerationTestCase(AccountsTestCase):
    """Tạo dữ liệu qua model students/companies/opportunities (data dictionary ROADMAP 6.1)."""

    def setUp(self):
        super().setUp()
        NOTIFICATIONS.clear()
        self._media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._media, True)
        override = override_settings(
            MEDIA_ROOT=self._media, MODERATION_NOTIFY_FUNC="apps.moderation.tests.helpers.record_notification"
        )
        override.enable()
        self.addCleanup(override.disable)

    # ---- factories
    def make_student(self, email="sv@example.com", name="Nguyễn Minh"):
        user = self.make_user(email)
        profile = apps.get_model("students", "StudentProfile").objects.create(user=user, full_name=name)
        return user, profile

    def make_certificate(self, profile, evidence=True, name="Python Fundamentals", **extra):
        return apps.get_model("students", "Certificate").objects.create(
            student=profile, name=name, issuer="Coursera", evidence=pdf() if evidence else None, **extra
        )

    def make_company(self, email="dn@example.com", name="Studio North", tax_code="0123456789",
                     document=True, account_status=UserStatus.ACTIVE, doc_name="gp.pdf", **extra):
        user = self.make_user(email, role=UserRole.EMPLOYER, status=account_status)
        company = apps.get_model("companies", "CompanyProfile").objects.create(
            user=user, name=name, tax_code=tax_code, field="Phần mềm", address="Hải Châu, Đà Nẵng", contact_name="Trần An", **extra
        )
        doc = None
        if document:
            doc = apps.get_model("companies", "LegalDocument").objects.create(company=company, license_no="GP-001", file=pdf(doc_name))
        return user, company, doc

    def make_opportunity(self, company, title="Python Developer Intern", status="PUBLISHED", **extra):
        return apps.get_model("opportunities", "Opportunity").objects.create(company=company, title=title, status=status, **extra)

    def make_ready_opportunity(self, status="PENDING", title="Python Developer Intern", company_status="VERIFIED",
                               account_status=UserStatus.ACTIVE, requirement=True, schedule=True, **extra):
        """Tin đủ điều kiện công khai (có yêu cầu, lịch, hạn đăng, doanh nghiệp VERIFIED); ghi đè từng phần để thử lỗi."""
        n = next(_COUNTER)
        user, company, _doc = self.make_company(f"dn{n}@example.com", f"Công ty {n}", f"{1000000000 + n}", document=False,
                                                account_status=account_status)
        company.status = company_status
        company.save(update_fields=["status"])
        fields = dict(description="Phát triển backend với Python và Django.", location="Hải Châu, Đà Nẵng", mode="Hybrid",
                      deadline=timezone.localdate() + timedelta(days=30))
        fields.update(extra)
        opp = self.make_opportunity(company, title=title, status=status, **fields)
        if requirement:
            apps.get_model("opportunities", "OpportunityRequirement").objects.create(opportunity=opp)
        if schedule:
            apps.get_model("schedules", "WorkSchedule").objects.create(
                opportunity=opp, weekday=1, start_time=time(13), end_time=time(17))
        return opp

    def reload(self, obj):
        return type(obj).objects.get(pk=obj.pk)
