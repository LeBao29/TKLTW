"""Regression tests for administrative profile inspection and private file access."""
import base64
from unittest import skipUnless

from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from apps.accounts.models import UserRole

from .base import AccountsTestCase

COMPLETE_SCHEMA = all(apps.is_installed(f"apps.{name}") for name in ("students", "companies", "catalogs", "mediafiles"))
PDF = b"%PDF-1.4\n% test evidence\n"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR8sAAAAASUVORK5CYII=")


def pdf(name):
    return SimpleUploadedFile(name, PDF, content_type="application/pdf")


def image(name):
    return SimpleUploadedFile(name, PNG, content_type="image/png")


@skipUnless(COMPLETE_SCHEMA, "requires full profile and mediafiles apps")
@override_settings(STORAGES={
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class AdminProfileTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.make_admin(codes=["accounts.manage_students", "accounts.manage_companies"]))
        self.student = self.make_user("student@example.com")
        school = apps.get_model("catalogs", "School").objects.create(name="VKU")
        major = apps.get_model("catalogs", "Major").objects.create(school=school, name="Software Engineering")
        self.profile = apps.get_model("students", "StudentProfile").objects.create(
            user=self.student, full_name="Nguyen Student", major=major, year=3, avatar=image("avatar.png"), bio="Profile bio"
        )
        self.cv = apps.get_model("students", "StudentCV").objects.create(
            student=self.profile, title="Backend CV", file=pdf("cv.pdf"), is_current=True
        )
        self.cert = apps.get_model("students", "Certificate").objects.create(
            student=self.profile, name="Python Certificate", issuer="Coursera", evidence=image("certificate.png")
        )
        skill = apps.get_model("catalogs", "Skill").objects.create(name="Python", category="Programming")
        self.skill = apps.get_model("students", "StudentSkill").objects.create(
            student=self.profile, skill=skill, level=4, evidence=pdf("skill.pdf")
        )
        apps.get_model("students", "Preference").objects.create(student=self.profile, mode="HYBRID", location="Da Nang")
        self.employer = self.make_user("employer@example.com", role=UserRole.EMPLOYER)
        self.company = apps.get_model("companies", "CompanyProfile").objects.create(
            user=self.employer, name="DataLab", tax_code="0401234567", field="Software",
            address="Da Nang", contact_name="HR Contact", contact_email="hr@example.com",
            logo=image("logo.png"),
        )
        self.doc = apps.get_model("companies", "LegalDocument").objects.create(
            company=self.company, license_no="GP-001", file=pdf("license.pdf")
        )

    def endpoint(self, kind, account, file_kind, obj):
        return reverse(f"accounts_admin:{kind}-profile-file", args=[account.pk, file_kind, obj.pk])

    def files(self):
        return [
            ("student", self.student, "avatar", self.profile, "image/png", PNG),
            ("student", self.student, "cv", self.cv, "application/pdf", PDF),
            ("student", self.student, "certificate", self.cert, "image/png", PNG),
            ("student", self.student, "skill", self.skill, "application/pdf", PDF),
            ("employer", self.employer, "logo", self.company, "image/png", PNG),
            ("employer", self.employer, "legal", self.doc, "application/pdf", PDF),
        ]

    def test_profile_details_and_search_include_names_and_all_file_links(self):
        student = self.client.get(reverse("accounts_admin:student-detail", args=[self.student.pk]))
        employer = self.client.get(reverse("accounts_admin:employer-detail", args=[self.employer.pk]))
        for text in ("Nguyen Student", "VKU", "Software Engineering", "Backend CV", "Python Certificate", "Da Nang", "Profile bio"):
            self.assertContains(student, text)
        for text in ("DataLab", "0401234567", "HR Contact", "hr@example.com", "GP-001"):
            self.assertContains(employer, text)
        for kind, account, file_kind, obj, _, _ in self.files():
            self.assertContains(student if kind == "student" else employer, self.endpoint(kind, account, file_kind, obj))
        self.assertContains(self.client.get(reverse("accounts_admin:student-list"), {"q": "Nguyen Student"}), self.student.email)
        self.assertContains(self.client.get(reverse("accounts_admin:employer-list"), {"q": "DataLab"}), self.employer.email)

    def test_database_storage_can_stream_all_six_file_types_and_download(self):
        for kind, account, file_kind, obj, mime, expected in self.files():
            url = self.endpoint(kind, account, file_kind, obj)
            for suffix in ("", "?download=1"):
                with self.subTest(file_kind=file_kind, suffix=suffix):
                    response = self.client.get(url + suffix)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response["Content-Type"], mime)
                    self.assertEqual(response["X-Content-Type-Options"], "nosniff")
                    self.assertIn("no-store", response["Cache-Control"])
                    self.assertIn("attachment" if suffix else "inline", response["Content-Disposition"])
                    self.assertEqual(b"".join(response.streaming_content), expected)
                    response.close()

    def test_missing_profile_and_missing_file_are_safe(self):
        other = self.make_user("missing@example.com")
        url = reverse("accounts_admin:student-detail", args=[other.pk])
        self.assertContains(self.client.get(url), "chưa có hồ sơ")
        self.assertFalse(apps.get_model("students", "StudentProfile").objects.filter(user=other).exists())
        self.cv.file.storage.delete(self.cv.file.name)
        detail = self.client.get(reverse("accounts_admin:student-detail", args=[self.student.pk]))
        self.assertContains(detail, "không còn trong bộ lưu trữ")
        self.assertEqual(self.client.get(self.endpoint("student", self.student, "cv", self.cv)).status_code, 404)

    def test_file_scope_and_permissions(self):
        other = self.make_user("other@example.com")
        self.assertEqual(self.client.get(self.endpoint("student", other, "cv", self.cv)).status_code, 404)
        self.assertEqual(self.client.get(self.endpoint("employer", self.employer, "cv", self.cv)).status_code, 404)
        only_students = self.make_admin("student-admin@example.com", codes=["accounts.manage_students"])
        self.login_as(only_students)
        self.assertEqual(self.client.get(reverse("accounts_admin:employer-detail", args=[self.employer.pk])).status_code, 403)
        self.assertEqual(self.client.get(self.endpoint("employer", self.employer, "legal", self.doc)).status_code, 403)
        self.login_as(self.student)
        for kind, account, file_kind, obj, _, _ in self.files():
            self.assertEqual(self.client.get(self.endpoint(kind, account, file_kind, obj)).status_code, 403)
        self.client.logout()
        url = self.endpoint("student", self.student, "cv", self.cv)
        self.assertIn(reverse("accounts:admin-login"), self.client.get(url).url)
