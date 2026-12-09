from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.moderation.tests.helpers import ModerationTestCase
from apps.opportunities.submission_service import submit_opportunity_for_review

class SubmissionTests(ModerationTestCase):
    def submit(self, opp, actor=None):
        return submit_opportunity_for_review(actor=actor if actor is not None else opp.company.user, opportunity_id=opp.pk)

    def test_success_and_repeat(self):
        opp = self.make_ready_opportunity(status='DRAFT')
        self.assertEqual(self.submit(opp).status, 'PENDING')
        opp.refresh_from_db()
        self.assertEqual(opp.status, 'PENDING')
        self.assertIsNone(opp.published_at)
        with self.assertRaises(ValidationError): self.submit(opp)

    def test_wrong_actor(self):
        opp = self.make_ready_opportunity(status='DRAFT')
        for role in ('STUDENT','ADMIN','EMPLOYER'):
            actor = self.make_user(f'wrong-{role.lower()}@example.invalid', role=role)
            with self.subTest(role=role), self.assertRaises(PermissionDenied): self.submit(opp, actor)
        opp.refresh_from_db(); self.assertEqual(opp.status,'DRAFT')

    def test_inactive_owner(self):
        for fields in ({'status':'LOCKED'}, {'is_active':False}, {'role':'STUDENT'}, {'role':'ADMIN'}):
            opp = self.make_ready_opportunity(status='DRAFT')
            owner = opp.company.user
            type(owner).objects.filter(pk=owner.pk).update(**fields)
            with self.subTest(fields=fields), self.assertRaises(PermissionDenied): self.submit(opp, owner)
            opp.refresh_from_db(); self.assertEqual(opp.status,'DRAFT')

    def test_invalid_listings(self):
        for fields in ({'company_status':'PENDING'}, {'requirement':False}, {'schedule':False}, {'description':' '}, {'slots':None}, {'hours_per_week':None}, {'deadline':timezone.localdate()-timedelta(days=1)}):
            opp = self.make_ready_opportunity(status='DRAFT', **fields)
            with self.subTest(fields=fields), self.assertRaises(ValidationError): self.submit(opp)
            opp.refresh_from_db(); self.assertEqual(opp.status,'DRAFT')

    def test_outer_rollback(self):
        opp = self.make_ready_opportunity(status='DRAFT')
        with transaction.atomic():
            self.submit(opp)
            transaction.set_rollback(True)
        opp.refresh_from_db(); self.assertEqual(opp.status,'DRAFT')

    def test_failure_after_save(self):
        opp = self.make_ready_opportunity(status='DRAFT')
        original = type(opp).save
        def fail(instance, *args, **kwargs):
            original(instance, *args, **kwargs)
            raise RuntimeError('injected failure')
        with patch.object(type(opp),'save',fail), self.assertRaises(RuntimeError): self.submit(opp)
        opp.refresh_from_db(); self.assertEqual(opp.status,'DRAFT')
