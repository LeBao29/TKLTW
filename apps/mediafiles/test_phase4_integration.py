"""Phase 4: email registration + phone login and private-file size boundaries."""
import re

from django.core import mail
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User, UserStatus
from apps.applications.test_helpers import create_shared_test_data
from apps.catalogs.models import Skill
from apps.companies.models import LegalDocument
from apps.mediafiles.models import StoredFile
from apps.students.models import Certificate, StudentSkill
from core.file_limits import MAX_PRIVATE_FILE_BYTES


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EmailRegistrationPhoneLoginTests(TestCase):
    password = "Phase4Test@123"

    def setUp(self):
        cache.clear()

    def data(self, **extra):
        return {
            "full_name": "Phase Four", "email": "phase4@example.com",
            "phone": "+84912345678", "school": "Test School",
            "major": "IT", "study_year": "3",
            "password1": self.password, "password2": self.password,
            "accept_terms": "on", **extra,
        }

    def test_email_otp_then_login_via_normalized_phone(self):
        register = reverse("accounts:register-student")
        self.assertContains(self.client.get(register), "không gửi OTP SMS")
        self.assertRedirects(self.client.post(register, self.data()), reverse("accounts:verify-email"))
        user = User.objects.get(email="phase4@example.com")
        self.assertEqual(user.status, UserStatus.PENDING)
        self.assertEqual(user.phone, "0912345678")
        self.assertEqual(mail.outbox[-1].to, [user.email])
        login_url = reverse("accounts:login")
        credentials = {"identifier": user.phone, "password": self.password, "role": "STUDENT"}
        self.assertEqual(self.client.post(login_url, credentials).status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
        self.assertEqual(self.client.post(reverse("accounts:verify-email"), {"email": user.email, "code": code}).status_code, 302)
        user.refresh_from_db()
        self.assertEqual(user.status, UserStatus.ACTIVE)
        self.client.logout()
        for identifier in (user.phone, "+84912345678", user.email):
            self.assertEqual(self.client.post(login_url, {**credentials, "identifier": identifier}).status_code, 302)
            self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))
            self.client.logout()

    def test_phone_is_optional_but_email_is_required(self):
        url = reverse("accounts:register-student")
        response = self.client.post(url, self.data(email=""))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("email"))
        self.assertFalse(User.objects.exists())
        self.assertEqual(self.client.post(url, self.data(phone="")).status_code, 302)
        self.assertIsNone(User.objects.get(email="phase4@example.com").phone)


@override_settings(STORAGES={
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class EvidenceSizeAndLegalDocumentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        d = create_shared_test_data()
        cls.student = d["student1"]
        cls.other_student = d["student2"]
        cls.company = d["company1"]
        cls.other_company = d["company2"]
        cls.admin = d["admin"]
        cls.skill = Skill.objects.create(name="Phase 4 Python", category="IT")

    def upload(self, size):
        return SimpleUploadedFile("proof.pdf", b"%PDF-" + b"0" * (size - 5), content_type="application/pdf")

    def cases(self):
        return (
            (self.student.user, "students:certificate-create", "evidence",
             {"name": "Certificate", "issuer": "Issuer"}, Certificate),
            (self.student.user, "students:skill-create", "evidence",
             {"skill": self.skill.pk, "level": 3}, StudentSkill),
            (self.company.user, "companies:legal-document", "file",
             {"tax_code": self.company.tax_code, "license_no": "GP-004"}, LegalDocument),
        )

    def test_all_three_upload_forms_reject_one_byte_over_limit(self):
        for user, route, field, data, model in self.cases():
            with self.subTest(route=route):
                self.client.force_login(user)
                self.assertContains(self.client.get(reverse(route)), "tối đa 5 MB")
                response = self.client.post(reverse(route), {**data, field: self.upload(MAX_PRIVATE_FILE_BYTES + 1)})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors.get(field))
                self.assertFalse(model.objects.exists())
        self.assertFalse(StoredFile.objects.exists())
        self.company.refresh_from_db()
        self.assertEqual(self.company.status, "VERIFIED")

    def test_exact_limit_is_stored_and_owner_downloads(self):
        for user, route, field, data, model in self.cases():
            with self.subTest(route=route):
                self.client.force_login(user)
                self.assertEqual(self.client.post(reverse(route), {**data, field: self.upload(MAX_PRIVATE_FILE_BYTES)}).status_code, 302)
                obj = model.objects.get()
                name = getattr(obj, field).name
                self.assertEqual(default_storage.size(name), MAX_PRIVATE_FILE_BYTES)
                download_name = {
                    Certificate: "students:certificate-evidence",
                    StudentSkill: "students:skill-evidence",
                    LegalDocument: "companies:legal-download",
                }[model]
                url = reverse(download_name, args=[obj.pk])
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(sum(len(chunk) for chunk in response.streaming_content), MAX_PRIVATE_FILE_BYTES)
                response.close()
                self.client.force_login(self.other_company.user if model is LegalDocument else self.other_student.user)
                self.assertEqual(self.client.get(url).status_code, 404)
        self.company.refresh_from_db()
        self.assertEqual(self.company.status, "PENDING")

    def test_oversized_certificate_edit_preserves_previous_file(self):
        cert = Certificate.objects.create(student=self.student, name="Verified", issuer="Issuer",
                                          evidence=self.upload(32), status="VERIFIED")
        old = cert.evidence.name
        self.client.force_login(self.student.user)
        response = self.client.post(reverse("students:certificate-edit", args=[cert.pk]), {
            "name": "New title", "issuer": "Issuer", "evidence": self.upload(MAX_PRIVATE_FILE_BYTES + 1)})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("evidence"))
        cert.refresh_from_db()
        self.assertEqual(cert.evidence.name, old)
        self.assertEqual(cert.status, "VERIFIED")
        self.assertTrue(default_storage.exists(old))

    def test_admin_oversized_upload_is_form_error(self):
        cv = Certificate.objects.create(student=self.student, name="Certificate", issuer="Issuer", evidence=self.upload(32))
        self.client.force_login(self.admin)
        url = reverse("admin:students_certificate_change", args=[cv.pk])
        response = self.client.post(url, {
            "student": self.student.pk, "name": "Certificate", "issuer": "Issuer",
            "status": "PENDING", "evidence": self.upload(MAX_PRIVATE_FILE_BYTES + 1), "_save": "Save"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["adminform"].form.errors.get("evidence"))
        cv.refresh_from_db()
        self.assertEqual(default_storage.size(cv.evidence.name), 32)
