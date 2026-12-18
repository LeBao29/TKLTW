import io
from PIL import Image
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.accounts.signals import user_registered
from apps.catalogs.models import Major, Position, School, Skill
from apps.students.models import (
    Certificate,
    ReviewStatus,
    Preference,
    StudentCV,
    StudentProfile,
    StudentSkill,
)

User = get_user_model()
VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
_png = io.BytesIO()
Image.new("RGB", (1, 1)).save(_png, format="PNG")
VALID_PNG = _png.getvalue()


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class StudentsAppTest(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="VKU")
        self.major = Major.objects.create(school=self.school, name="Kỹ thuật phần mềm")
        self.skill_py = Skill.objects.create(category="Language", name="Python")
        self.pos_be = Position.objects.create(field="Web", name="Backend Intern")

        self.student1 = User.objects.create_user(
            email="sv1@interndn.local",
            password="Password123",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
        )
        self.student2 = User.objects.create_user(
            email="sv2@interndn.local",
            password="Password123",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
        )
        self.employer = User.objects.create_user(
            email="dn1@interndn.local",
            password="Password123",
            role=UserRole.EMPLOYER,
            status=UserStatus.ACTIVE,
        )

    def test_signal_creates_student_profile_on_register(self):
        user_registered.send(
            sender=self.__class__,
            user=self.student1,
            role=UserRole.STUDENT,
            profile={
                "full_name": "Nguyễn Minh",
                "school": "VKU",
                "major": "Kỹ thuật phần mềm",
                "study_year": 3,
            },
        )
        profile = StudentProfile.objects.get(user=self.student1)
        self.assertEqual(profile.full_name, "Nguyễn Minh")
        self.assertEqual(profile.major, self.major)
        self.assertEqual(profile.year, 3)

    def test_employer_cannot_access_student_profile_pages(self):
        self.client.force_login(self.employer)
        resp = self.client.get(reverse("students:profile"))
        self.assertEqual(resp.status_code, 403)

    def test_profile_update_avatar_and_invalid_file_rejected(self):
        self.client.force_login(self.student1)
        bad_avatar = SimpleUploadedFile("fake.png", b"not-a-png", content_type="image/png")
        resp_bad = self.client.post(
            reverse("students:profile-edit"),
            {"full_name": "Nguyễn Minh", "year": 3, "avatar": bad_avatar},
        )
        self.assertEqual(resp_bad.status_code, 200)

        good_avatar = SimpleUploadedFile("avatar.png", VALID_PNG, content_type="image/png")
        resp_ok = self.client.post(
            reverse("students:profile-edit"),
            {"full_name": "Nguyễn Minh", "major": self.major.pk, "year": 3, "avatar": good_avatar},
        )
        self.assertRedirects(resp_ok, reverse("students:profile"))
        profile = StudentProfile.objects.get(user=self.student1)
        self.assertEqual(profile.full_name, "Nguyễn Minh")
        self.assertTrue(bool(profile.avatar.name))

    def test_cv_upload_single_current_and_cross_account_blocked(self):
        self.client.force_login(self.student1)
        cv1 = SimpleUploadedFile("cv1.pdf", VALID_PDF, content_type="application/pdf")
        cv2 = SimpleUploadedFile("cv2.pdf", VALID_PDF, content_type="application/pdf")

        self.client.post(reverse("students:cv-upload"), {"title": "CV 1", "file": cv1})
        self.client.post(reverse("students:cv-upload"), {"title": "CV 2", "file": cv2})

        profile1 = StudentProfile.objects.get(user=self.student1)
        self.assertEqual(StudentCV.objects.filter(student=profile1, is_current=True).count(), 1)
        current = StudentCV.objects.get(student=profile1, is_current=True)
        self.assertEqual(current.title, "CV 2")

        # Student 2 cannot download or delete Student 1's CV
        self.client.force_login(self.student2)
        self.assertEqual(
            self.client.get(reverse("students:cv-download", args=[current.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("students:cv-delete", args=[current.pk])).status_code,
            404,
        )

    def test_certificate_resubmission_resets_status_to_pending(self):
        profile1 = StudentProfile.objects.create(user=self.student1, full_name="SV 1")
        cert = Certificate.objects.create(
            student=profile1,
            name="Python Fundamentals",
            issuer="Coursera",
            status=ReviewStatus.REJECTED,
            review_note="Mờ ảnh",
        )
        self.client.force_login(self.student1)
        ev = SimpleUploadedFile("cert.pdf", VALID_PDF, content_type="application/pdf")
        resp = self.client.post(
            reverse("students:certificate-edit", args=[cert.pk]),
            {"name": "Python Fundamentals", "issuer": "Coursera", "evidence": ev},
        )
        self.assertRedirects(resp, reverse("students:profile"))
        cert.refresh_from_db()
        self.assertEqual(cert.status, ReviewStatus.PENDING)
        self.assertEqual(cert.review_note, "")

    def test_skills_and_preferences_crud_and_validation(self):
        self.client.force_login(self.student1)
        # Add skill (MD010, MD011)
        resp = self.client.post(
            reverse("students:skill-create"),
            {"skill": self.skill_py.pk, "level": 4, "evidence": SimpleUploadedFile("skill.pdf", VALID_PDF, content_type="application/pdf")},
        )
        self.assertRedirects(resp, reverse("students:profile"))
        self.assertEqual(StudentSkill.objects.count(), 1)

        # Duplicate skill rejected
        resp_dup = self.client.post(
            reverse("students:skill-create"),
            {"skill": self.skill_py.pk, "level": 5},
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(StudentSkill.objects.count(), 1)

        # Empty preference rejected (MD012-014)
        resp_empty = self.client.post(reverse("students:preference-create"), {})
        self.assertEqual(resp_empty.status_code, 200)
        self.assertEqual(Preference.objects.count(), 0)

        # Valid preference saved
        resp_pref = self.client.post(
            reverse("students:preference-create"),
            {"position": self.pos_be.pk, "mode": "HYBRID", "location": "Hải Châu, Đà Nẵng"},
        )
        self.assertRedirects(resp_pref, reverse("students:profile"))
        self.assertEqual(Preference.objects.count(), 1)

    def test_roadmap_dashboard_profile_checklist_and_empty_matching(self):
        StudentProfile.objects.create(user=self.student1, full_name="SV 1", major=self.major, year=3)
        self.client.force_login(self.student1)
        response = self.client.get(reverse("students:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["profile_completed"], 1)
        self.assertEqual(response.context["applications_count"], 0)
        self.assertContains(response, "Chưa có kết quả Matching")
        self.assertContains(response, "20%")

    def test_certificate_private_evidence_edit_download_and_missing_file(self):
        profile, _ = StudentProfile.objects.get_or_create(user=self.student1, defaults={"full_name": "SV 1"})
        cert = Certificate.objects.create(student=profile, name="Python", issuer="Coursera",
            evidence=SimpleUploadedFile("cert.png", VALID_PNG, content_type="image/png"))
        edit = reverse("students:certificate-edit", args=[cert.pk])
        download = reverse("students:certificate-evidence", args=[cert.pk])
        self.client.force_login(self.student1)
        response = self.client.get(edit)
        self.assertContains(response, download)
        self.assertNotContains(response, cert.evidence.url)
        response = self.client.get(download)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), VALID_PNG)
        response.close()
        self.client.force_login(self.student2)
        self.assertEqual(self.client.get(download).status_code, 404)
        self.client.force_login(self.student1)
        cert.evidence.storage.delete(cert.evidence.name)
        self.assertRedirects(self.client.get(download), edit)
        self.assertContains(self.client.get(edit), "Tệp minh chứng không còn trong bộ lưu trữ")
        self.assertRedirects(self.client.post(edit, {"name": "Python", "issuer": "Coursera",
            "evidence": SimpleUploadedFile("new.png", VALID_PNG, content_type="image/png")}), reverse("students:profile"))
        cert.refresh_from_db()
        self.assertTrue(cert.evidence.storage.exists(cert.evidence.name))
