from django.db import IntegrityError, transaction

from apps.moderation.models import AppendOnlyError, AuditLog, Report

from .helpers import ModerationTestCase


class AuditLogTests(ModerationTestCase):
    def test_append_only(self):
        row = AuditLog.objects.create(action="x", metadata={"a": 1})
        with self.assertRaises(AppendOnlyError):
            row.reason = "sửa"
            row.save()
        with self.assertRaises(AppendOnlyError):
            row.delete()
        with self.assertRaises(AppendOnlyError):
            AuditLog.objects.filter(pk=row.pk).update(reason="sửa")
        with self.assertRaises(AppendOnlyError):
            AuditLog.objects.all().delete()
        self.assertEqual(AuditLog.objects.count(), 1)

    def test_log_event_writes_row_and_filters_secrets(self):
        from apps.accounts.audit import log_event
        user = self.make_user()
        log_event("demo", actor=user, target=user, reason="lý do", password="x", otp="1", token="t", code="123456", reason_code="ok")
        row = AuditLog.objects.get()
        self.assertEqual((row.actor_id, row.target_type, row.target_id, row.reason), (user.pk, "accounts.User", user.pk, "lý do"))
        self.assertEqual(row.metadata, {"reason_code": "ok"})


class ReportConstraintTests(ModerationTestCase):
    def test_exactly_one_target(self):
        student, _ = self.make_student()
        company_user, company, _doc = self.make_company()
        opp = self.make_opportunity(company)
        base = dict(reporter=student, title="t", reason="r")
        for kwargs in ({}, {"target_user": company_user, "target_opportunity": opp}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Report.objects.create(**base, **kwargs)
        report = Report.objects.create(**base, target_user=company_user)
        self.assertRegex(report.code, r"^RPT-\d{4}-\d{6}$")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.filter(pk=report.pk).update(status="WEIRD")
