from django.urls import reverse
from django.test import override_settings
from config.test_settings import TEMPLATES
from apps.moderation.tests.helpers import ModerationTestCase
from apps.opportunities.models import Opportunity, OpportunityRequirement

@override_settings(ROOT_URLCONF='config.schema_test_urls', TEMPLATES=TEMPLATES)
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
