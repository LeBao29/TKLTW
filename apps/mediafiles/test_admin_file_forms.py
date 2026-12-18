"""Regression coverage for Django admin forms using private database storage."""
import io

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import Skill
from apps.companies.models import CompanyProfile, LegalDocument
from apps.students.models import Certificate, StudentCV, StudentProfile, StudentSkill


@override_settings(STORAGES={
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PrivateAdminFileFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.admin = users.objects.create_superuser(email="files-admin@example.com", password="TestOnly@12345")
        cls.student_user = users.objects.create_user(email="files-student@example.com", role="STUDENT", status="ACTIVE")
        employer = users.objects.create_user(email="files-company@example.com", role="EMPLOYER", status="ACTIVE")
        stream = io.BytesIO()
        Image.new("RGB", (2, 2)).save(stream, format="PNG")
        cls.png = stream.getvalue()
        cls.pdf = b"%PDF-1.4\n% regression fixture\n"
        cls.student = StudentProfile.objects.create(
            user=cls.student_user, full_name="Student", avatar=cls.upload("avatar.png", image=True))
        cls.cv = StudentCV.objects.create(
            student=cls.student, title="CV", file=cls.upload("cv.pdf"))
        cls.certificate = Certificate.objects.create(
            student=cls.student, name="Certificate", issuer="Issuer", evidence=cls.upload("cert.pdf"))
        skill = Skill.objects.create(name="Python", category="IT")
        cls.skill = StudentSkill.objects.create(
            student=cls.student, skill=skill, level=3, evidence=cls.upload("skill.pdf"))
        cls.company = CompanyProfile.objects.create(
            user=employer, name="Company", tax_code="0401234567", field="IT",
            address="Da Nang", contact_name="HR", contact_email=employer.email,
            logo=cls.upload("logo.png", image=True))
        cls.legal = LegalDocument.objects.create(
            company=cls.company, license_no="GP-001", file=cls.upload("legal.pdf"))

    @classmethod
    def upload(cls, name, image=False):
        return SimpleUploadedFile(name, cls.png if image else cls.pdf,
                                  content_type="image/png" if image else "application/pdf")

    def setUp(self):
        self.client.force_login(self.admin)

    def cases(self):
        return (
            (self.student, "avatar", True, True, {"user": self.student.user_id, "full_name": "Student"}),
            (self.cv, "file", False, False, {"student": self.student.pk, "title": "CV"}),
            (self.certificate, "evidence", False, True, {
                "student": self.student.pk, "name": "Certificate", "issuer": "Issuer", "status": "PENDING"}),
            (self.skill, "evidence", False, True, {
                "student": self.student.pk, "skill": self.skill.skill_id, "level": 3}),
            (self.company, "logo", True, True, {
                "user": self.company.user_id, "name": "Company", "tax_code": "0401234567",
                "field": "IT", "address": "Da Nang", "contact_name": "HR",
                "contact_email": self.company.contact_email, "status": "PENDING"}),
            (self.legal, "file", False, False, {
                "company": self.company.pk, "license_no": "GP-001", "status": "PENDING"}),
        )

    def url(self, obj):
        return reverse(f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change", args=[obj.pk])

    def test_all_six_change_pages_render_existing_private_files(self):
        for obj, field, _, optional, _ in self.cases():
            with self.subTest(model=obj._meta.label):
                name = getattr(obj, field).name
                with self.assertRaises(NotImplementedError):
                    default_storage.url(name)
                response = self.client.get(self.url(obj))
                self.assertContains(response, f'name="{field}"')
                self.assertContains(response, "Đã có tệp")
                self.assertNotContains(response, f'href="{name}"')
                if optional:
                    self.assertContains(response, f'name="{field}-clear"')
                else:
                    self.assertNotContains(response, f'name="{field}-clear"')

    def test_all_six_change_pages_keep_existing_file_without_upload(self):
        for obj, field, _, _, data in self.cases():
            with self.subTest(model=obj._meta.label):
                name = getattr(obj, field).name
                response = self.client.post(self.url(obj), {**data, "_save": "Save"})
                self.assertEqual(response.status_code, 302)
                obj.refresh_from_db()
                self.assertEqual(getattr(obj, field).name, name)
                self.assertTrue(default_storage.exists(name))

    def test_all_six_change_pages_replace_file(self):
        for obj, field, image, _, data in self.cases():
            with self.subTest(model=obj._meta.label):
                old = getattr(obj, field).name
                upload = self.upload("replacement.png" if image else "replacement.pdf", image)
                response = self.client.post(self.url(obj), {**data, field: upload, "_save": "Save"})
                self.assertEqual(response.status_code, 302)
                obj.refresh_from_db()
                name = getattr(obj, field).name
                self.assertNotEqual(name, old)
                with default_storage.open(name) as handle:
                    self.assertEqual(handle.read(), self.png if image else self.pdf)

    def test_optional_files_can_be_cleared_and_required_files_cannot(self):
        for obj, field, _, optional, data in self.cases():
            with self.subTest(model=obj._meta.label):
                old = getattr(obj, field).name
                response = self.client.post(self.url(obj), {**data, f"{field}-clear": "on", "_save": "Save"})
                self.assertEqual(response.status_code, 302)
                obj.refresh_from_db()
                if optional:
                    self.assertFalse(getattr(obj, field))
                else:
                    self.assertEqual(getattr(obj, field).name, old)

    def test_missing_file_does_not_break_change_page(self):
        for obj, field, _, _, _ in self.cases():
            with self.subTest(model=obj._meta.label):
                default_storage.delete(getattr(obj, field).name)
                self.assertEqual(self.client.get(self.url(obj)).status_code, 200)

    def test_student_and_guest_cannot_access_edit_pages(self):
        self.client.logout()
        for obj, *_ in self.cases():
            with self.subTest(model=obj._meta.label, role="guest"):
                self.assertEqual(self.client.get(self.url(obj)).status_code, 302)
        self.client.force_login(self.student_user)
        for obj, *_ in self.cases():
            with self.subTest(model=obj._meta.label, role="student"):
                self.assertEqual(self.client.get(self.url(obj)).status_code, 302)
