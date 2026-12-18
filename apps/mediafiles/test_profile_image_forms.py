"""Regression tests for editing existing images using production storage."""
import io

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile


@override_settings(
    ROOT_URLCONF="config.application_urls",
    STORAGES={
        "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class PrivateProfileImageFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.employer = user_model.objects.create_user(
            email="logo-regression@example.com", role="EMPLOYER", status="ACTIVE")
        cls.student = user_model.objects.create_user(
            email="avatar-regression@example.com", role="STUDENT", status="ACTIVE")
        stream = io.BytesIO()
        Image.new("RGB", (2, 2)).save(stream, format="PNG")
        cls.png = stream.getvalue()
        cls.company = CompanyProfile.objects.create(
            user=cls.employer, name="Company", tax_code="0401234567",
            field="IT", address="Da Nang", contact_name="HR",
            contact_email=cls.employer.email, logo=default_storage.save(
                "companies/logos/existing.png", ContentFile(cls.png)))
        cls.profile = StudentProfile.objects.create(
            user=cls.student, full_name="Student", avatar=default_storage.save(
                "students/avatars/existing.png", ContentFile(cls.png)))

    def test_employer_can_edit_keep_replace_and_clear_logo(self):
        self.client.force_login(self.employer)
        url = reverse("companies:profile-edit")
        original = self.company.logo.name
        with self.assertRaises(NotImplementedError):
            default_storage.url(original)
        self.assertContains(self.client.get(url), 'name="logo-clear"')
        data = {"name": "Updated company", "field": "IT", "address": "Da Nang"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.company.refresh_from_db()
        self.assertEqual(self.company.logo.name, original)
        self.assertTrue(default_storage.exists(original))
        response = self.client.post(url, dict(data, logo=SimpleUploadedFile(
            "new.png", self.png, content_type="image/png")))
        self.assertEqual(response.status_code, 302)
        self.company.refresh_from_db()
        self.assertNotEqual(self.company.logo.name, original)
        self.assertTrue(default_storage.exists(self.company.logo.name))
        self.assertEqual(self.client.post(url, dict(data, **{"logo-clear": "on"})).status_code, 302)
        self.company.refresh_from_db()
        self.assertFalse(self.company.logo)

    def test_student_can_edit_keep_and_clear_avatar(self):
        self.client.force_login(self.student)
        url = reverse("students:profile-edit")
        original = self.profile.avatar.name
        self.assertContains(self.client.get(url), 'name="avatar-clear"')
        data = {"full_name": "Updated student", "year": 3}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.avatar.name, original)
        self.assertTrue(default_storage.exists(original))
        self.assertEqual(self.client.post(url, dict(data, **{"avatar-clear": "on"})).status_code, 302)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.avatar)

    def test_missing_logo_file_does_not_break_edit_page(self):
        self.client.force_login(self.employer)
        default_storage.delete(self.company.logo.name)
        self.assertContains(self.client.get(reverse("companies:profile-edit")), 'name="logo-clear"')
