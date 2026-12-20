from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.applications.test_helpers import create_shared_test_data
from apps.catalogs.models import Skill
from apps.students.models import Certificate, StudentSkill
from .models import CompanyStaffGrant


class RoleHotfixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()
        cls.company = cls.data["company1"]
        cls.other = cls.data["company2"]
        cls.application = cls.data["application1"]
        cls.student = cls.application.student
        cls.other_student = cls.data["student2"]
        cls.staff = User.objects.create_user(email="staff-hotfix@example.com", role="EMPLOYER", status="ACTIVE")
        cls.grant = CompanyStaffGrant.objects.create(
            company=cls.company, user=cls.staff, role="INTAKE", active=True)
        cls.foreign_staff = User.objects.create_user(email="foreign-hotfix@example.com", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.other, user=cls.foreign_staff, role="INTAKE", active=True)
        cls.mentor = User.objects.create_user(email="mentor-hotfix@example.com", role="EMPLOYER", status="ACTIVE")
        CompanyStaffGrant.objects.create(company=cls.company, user=cls.mentor, role="MENTOR", active=True)
        cls.certificate = Certificate.objects.create(student=cls.student, name="Python certificate",
            issuer="Issuer", evidence=ContentFile(b"%PDF-1.4\n%%EOF", name="python.pdf"))
        cls.other_certificate = Certificate.objects.create(student=cls.other_student, name="Private other cert",
            issuer="Issuer", evidence=ContentFile(b"%PDF-1.4\n%%EOF", name="private.pdf"))
        cls.skill = StudentSkill.objects.create(student=cls.student, skill=Skill.objects.create(name="Hotfix Python", category="IT"),
            level=4, evidence=ContentFile(b"%PDF-1.4\n%%EOF", name="skill.pdf"))
        cls.student.avatar.save("avatar.png", ContentFile(b"test image bytes"))
        cls.profile_url = reverse("companies:candidate-profile", args=[cls.application.pk])
        cls.manage_url = reverse("companies:staff-manage")

    def file_url(self, kind, obj):
        return reverse("companies:candidate-file", args=[self.application.pk, kind, obj.pk])

    def set_roles(self, actor, roles, user=None):
        self.client.force_login(actor)
        return self.client.post(self.manage_url, {"action": "set-roles", "staff": (user or self.staff).pk, "roles": roles})

    def test_change_existing_staff_roles_preserves_grant_history_and_user(self):
        self.client.force_login(self.company.user)
        self.assertContains(self.client.get(self.manage_url), "Lưu vai trò")
        self.assertEqual(self.set_roles(self.company.user, ["INTAKE", "RECRUITER"]).status_code, 302)
        recruiter = CompanyStaffGrant.objects.get(company=self.company, user=self.staff, role="RECRUITER")
        self.assertTrue(recruiter.active)
        self.assertEqual(self.set_roles(self.company.user, ["RECRUITER"]).status_code, 302)
        self.grant.refresh_from_db()
        self.assertFalse(self.grant.active)
        self.assertEqual(self.set_roles(self.company.user, ["INTAKE", "RECRUITER"]).status_code, 302)
        self.grant.refresh_from_db()
        self.assertTrue(self.grant.active)
        self.assertEqual(CompanyStaffGrant.objects.filter(company=self.company, user=self.staff).count(), 2)
        self.assertEqual(self.set_roles(self.company.user, []).status_code, 302)
        self.assertFalse(CompanyStaffGrant.objects.filter(company=self.company, user=self.staff, active=True).exists())

    def test_role_edit_requires_owner_and_matching_company(self):
        self.assertEqual(self.set_roles(self.company.user, ["OWNER"]).status_code, 403)
        self.assertEqual(self.set_roles(self.other.user, ["RECRUITER"]).status_code, 404)
        self.assertEqual(self.set_roles(self.company.user, ["RECRUITER"], self.foreign_staff).status_code, 404)
        self.assertEqual(self.set_roles(self.staff, ["RECRUITER"]).status_code, 404)
        self.assertFalse(CompanyStaffGrant.objects.filter(company=self.company, user=self.staff, role="RECRUITER").exists())

    def test_intake_sees_candidate_and_can_open_owned_evidence(self):
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("companies:staff-home")), self.profile_url)
        response = self.client.get(self.profile_url)
        self.assertContains(response, self.student.full_name)
        self.assertContains(response, self.certificate.name)
        self.assertContains(response, self.skill.skill.name)
        self.assertNotContains(response, self.other_certificate.name)
        for kind, obj, content_type in [
            ("avatar", self.student, "image/png"), ("certificate", self.certificate, "application/pdf"),
            ("skill", self.skill, "application/pdf"),
        ]:
            response = self.client.get(self.file_url(kind, obj))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], content_type)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(response["X-Content-Type-Options"], "nosniff")
            self.assertTrue(b"".join(response.streaming_content))
            response.close()
        self.assertEqual(self.client.get(self.file_url("certificate", self.other_certificate)).status_code, 404)
        self.assertEqual(self.client.post(self.profile_url).status_code, 405)

    def test_candidate_access_ends_after_handoff_and_revocation(self):
        for user in [self.foreign_staff, self.mentor, self.other.user]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.profile_url).status_code, 404)
            self.assertEqual(self.client.get(self.file_url("certificate", self.certificate)).status_code, 404)
        self.client.force_login(self.staff)
        self.application.status = "REVIEWING"
        self.application.save(update_fields=["status"])
        self.assertEqual(self.client.get(self.profile_url).status_code, 404)
        self.assertEqual(self.client.get(self.file_url("certificate", self.certificate)).status_code, 404)
        self.application.status = "SUBMITTED"
        self.application.save(update_fields=["status"])
        self.grant.active = False
        self.grant.save(update_fields=["active"])
        self.assertEqual(self.client.get(self.profile_url).status_code, 404)
        self.assertEqual(self.client.get(self.file_url("certificate", self.certificate)).status_code, 404)
        self.client.force_login(self.company.user)
        self.assertEqual(self.client.get(self.profile_url).status_code, 200)

    def test_missing_candidate_file_is_404(self):
        self.client.force_login(self.staff)
        self.certificate.evidence.storage.delete(self.certificate.evidence.name)
        self.assertContains(self.client.get(self.profile_url), "Tệp không còn trong bộ lưu trữ")
        self.assertEqual(self.client.get(self.file_url("certificate", self.certificate)).status_code, 404)
