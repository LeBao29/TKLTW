from datetime import timedelta
from django.urls import reverse
from django.utils import timezone
from apps.opportunities.lifecycle import expire_due_opportunities
from apps.moderation import opportunity_services as svc
from apps.applications.models import Application
from django.test import override_settings
from config.test_settings import TEMPLATES
from apps.moderation.tests.helpers import ModerationTestCase
from apps.opportunities.models import Opportunity, OpportunityRequirement

@override_settings(ROOT_URLCONF='config.application_urls', TEMPLATES=TEMPLATES)
class EmployerWorkspaceTests(ModerationTestCase):
    def url(self, name, pk=None):
        return reverse("opportunities:" + name, args=[pk] if pk else [])

    def test_create_draft_and_submit(self):
        ready = self.make_ready_opportunity(status="DRAFT")
        self.client.force_login(ready.company.user)
        response = self.client.post(self.url("create"), {"title": "Tin mới", "position": ready.position_id})
        self.assertEqual(response.status_code, 302)
        job = Opportunity.objects.get(title="Tin mới")
        self.assertEqual(job.company_id, ready.company_id)
        self.assertEqual(job.status, "DRAFT")
        self.assertEqual(self.client.get(self.url("detail", job.pk)).status_code, 200)
        self.client.post(self.url("action", job.pk), {"action": "submit"})
        job.refresh_from_db()
        self.assertEqual(job.status, "DRAFT")
        self.client.post(self.url("action", ready.pk), {"action": "submit"})
        ready.refresh_from_db()
        self.assertEqual(ready.status, "PENDING")

    def test_owner_and_role(self):
        job = self.make_ready_opportunity(status="DRAFT")
        other = self.make_ready_opportunity(status="DRAFT")
        self.client.force_login(other.company.user)
        self.assertEqual(self.client.get(self.url("detail", job.pk)).status_code, 404)
        self.assertEqual(self.client.post(self.url("action", job.pk), {"action": "submit"}).status_code, 404)
        student = self.make_user("workspace-student@example.com")
        self.client.force_login(student)
        self.assertEqual(self.client.get(self.url("list")).status_code, 403)

    def test_renewal_requires_review_and_preserves_applications(self):
        today = timezone.localdate()
        job = self.make_ready_opportunity(status="PUBLISHED", deadline=today-timedelta(days=1), published_at=timezone.now()-timedelta(days=10))
        original_published_at = job.published_at
        _, student = self.make_student("renew-student@example.com")
        app = Application.objects.create(student=student, opportunity=job, status="SUBMITTED")
        self.client.force_login(job.company.user)
        data = {"action": "renew", "deadline": today+timedelta(days=7), "end_date": job.end_date}
        self.assertContains(self.client.get(self.url("list"), {"status": "EXPIRED"}), job.title)
        self.assertRedirects(self.client.post(self.url("action", job.pk), data), self.url("detail", job.pk))
        job.refresh_from_db()
        self.assertEqual(job.status, "PENDING")
        self.assertEqual(job.deadline, data["deadline"])
        self.assertFalse(svc.public_queryset().filter(pk=job.pk).exists())
        app.refresh_from_db()
        self.assertEqual((app.opportunity_id, app.status), (job.pk, "SUBMITTED"))
        svc.review_opportunity(actor=self.make_admin(codes=["moderation.review_opportunity"]),
                               opportunity_id=job.pk, decision="PUBLISHED")
        self.assertTrue(svc.public_queryset().filter(pk=job.pk).exists())
        job.refresh_from_db()
        self.assertEqual(job.published_at, original_published_at)

    def test_renewal_invalid_and_other_owner(self):
        today = timezone.localdate()
        job = self.make_ready_opportunity(status="PUBLISHED")
        other = self.make_ready_opportunity(status="PUBLISHED")
        data = {"action": "renew", "deadline": job.deadline, "end_date": job.end_date}
        self.client.force_login(other.company.user)
        self.assertEqual(self.client.post(self.url("action", job.pk), data).status_code, 404)
        self.client.force_login(job.company.user)
        resp = self.client.post(self.url("action", job.pk), data)
        self.assertContains(resp, "Hạn mới phải")
        job.refresh_from_db()
        self.assertEqual(job.status, "PUBLISHED")
        job.status = "REMOVED"
        job.save(update_fields=["status"])
        self.client.post(self.url("action", job.pk), dict(data, deadline=today+timedelta(days=35)))
        job.refresh_from_db()
        self.assertEqual(job.status, "REMOVED")

    def test_expiry_counts_and_persisted_state(self):
        today = timezone.localdate()
        old = self.make_ready_opportunity(status="PUBLISHED", deadline=today-timedelta(days=1))
        ended = self.make_ready_opportunity(status="PAUSED", start_date=today-timedelta(days=7), end_date=today-timedelta(days=1))
        live = self.make_ready_opportunity(status="PUBLISHED", deadline=today, end_date=today)
        removed = self.make_ready_opportunity(status="REMOVED", deadline=today-timedelta(days=1))
        self.assertEqual(svc.status_counts()["EXPIRED"], 2)
        self.assertEqual(svc.status_counts()["PUBLISHED"], 1)
        self.assertFalse(svc.public_queryset().filter(pk=old.pk).exists())
        self.assertTrue(svc.public_queryset().filter(pk=live.pk).exists())
        self.assertEqual(expire_due_opportunities(today), 2)
        self.assertEqual(expire_due_opportunities(today), 0)
        for obj, status in [(old, "EXPIRED"), (ended, "EXPIRED"), (live, "PUBLISHED"), (removed, "REMOVED")]:
            obj.refresh_from_db()
            self.assertEqual(obj.status, status)

    def test_revision_keeps_published_listing_and_allows_schedule_editing(self):
        job = self.make_ready_opportunity(status="PUBLISHED", published_at=timezone.now())
        self.client.force_login(job.company.user)
        self.client.post(self.url("action", job.pk), {"action": "revise"})
        job.refresh_from_db()
        self.assertEqual(job.status, "DRAFT")
        self.client.post(self.url("action", job.pk), {"action": "delete"})
        self.assertTrue(Opportunity.objects.filter(pk=job.pk).exists())
        self.client.post(self.url("action", job.pk), {"action": "submit"})
        job.refresh_from_db()
        self.assertEqual(job.status, "PENDING")

    def test_requirement_and_lifecycle(self):
        job = self.make_ready_opportunity(status="DRAFT")
        self.client.force_login(job.company.user)
        req = OpportunityRequirement.objects.get(opportunity=job)
        self.client.post(self.url("requirement", job.pk), {"skill": req.skill_id, "min_level": 4, "required": "on"})
        req.refresh_from_db()
        self.assertEqual(req.min_level, 4)
        job.status = "PUBLISHED"
        job.save(update_fields=["status"])
        self.client.post(self.url("requirement", job.pk), {"remove": req.pk})
        self.assertTrue(OpportunityRequirement.objects.filter(pk=req.pk).exists())
        for command, status in [("pause", "PAUSED"), ("resume", "PUBLISHED"), ("close", "CLOSED")]:
            self.client.post(self.url("action", job.pk), {"action": command})
            job.refresh_from_db()
            self.assertEqual(job.status, status)
