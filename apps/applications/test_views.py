
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import UserStatus
from apps.students.models import StudentCV
from apps.notifications.models import Notification
from apps.notifications.services import create_notification

from .models import Application, ApplicationStatus
from .services import submit_application
from .test_helpers import create_shared_test_data

S = ApplicationStatus
PDF_CONTENT = b"%PDF-1.4\nTest CV content\n%%EOF"


class ApplicationViewTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()

        cls.student1 = data["student1"]
        cls.student2 = data["student2"]
        cls.company1 = data["company1"]
        cls.company2 = data["company2"]
        cls.opportunity1 = data["opportunity1"]
        cls.opportunity2 = data["opportunity2"]
        cls.application = data["application1"]
        cls.admin = data["admin"]

    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)

        settings_override = override_settings(
            MEDIA_ROOT=self.media_dir.name
        )
        settings_override.enable()
        self.addCleanup(settings_override.disable)

    def url(self, name, pk=None):
        return reverse(
            f"applications:{name}",
            kwargs={"pk": pk or self.application.pk},
        )

    def login(self, user):
        self.client.force_login(user)

    def create_cv(self, student):
        cv = StudentCV(
            student=student,
            title="Test CV",
            is_current=True,
        )
        cv.file.save(
            "test_cv.pdf",
            ContentFile(PDF_CONTENT),
            save=False,
        )
        cv.save()
        return cv

    def submit_with_cv(self):
        cv = self.create_cv(self.student2)

        application = submit_application(
            actor=self.student2.user,
            opportunity_id=self.opportunity2.pk,
            cv_id=cv.pk,
            cover_note="Test CV submission",
        )

        return cv, application

    # AV01
    def test_01_anonymous_user_redirected(self):
        response = self.client.get(
            reverse("applications:student-list")
        )
        self.assertEqual(response.status_code, 302)

    # AV02
    def test_02_student_list_renders(self):
        self.login(self.student1.user)

        response = self.client.get(
            reverse("applications:student-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.application,
            response.context["applications"],
        )

    # AV03
    def test_03_student_list_excludes_other_students(self):
        self.login(self.student2.user)

        response = self.client.get(
            reverse("applications:student-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["applications"].count(),
            0,
        )

    # AV04
    def test_04_employer_list_renders(self):
        self.login(self.company1.user)

        response = self.client.get(
            reverse("applications:employer-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.application,
            response.context["applications"],
        )

    # AV05
    def test_05_employer_list_excludes_other_companies(self):
        self.login(self.company2.user)

        response = self.client.get(
            reverse("applications:employer-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["applications"].count(),
            0,
        )

    # AV06
    def test_06_student_cannot_access_employer_list(self):
        self.login(self.student1.user)

        response = self.client.get(
            reverse("applications:employer-list")
        )

        self.assertEqual(response.status_code, 403)

    # AV07
    def test_07_employer_cannot_access_student_list(self):
        self.login(self.company1.user)

        response = self.client.get(
            reverse("applications:student-list")
        )

        self.assertEqual(response.status_code, 403)

    # AV08
    def test_08_student_can_view_owned_application(self):
        self.login(self.student1.user)

        response = self.client.get(self.url("detail"))
        self.assertEqual(response.status_code, 200)

    # AV09
    def test_09_employer_can_view_owned_application(self):
        self.login(self.company1.user)

        response = self.client.get(self.url("detail"))
        self.assertEqual(response.status_code, 200)

    # AV10
    def test_10_outsiders_cannot_view_application(self):
        for user in [
            self.student2.user,
            self.company2.user,
        ]:
            with self.subTest(user=user.email):
                self.login(user)

                response = self.client.get(
                    self.url("detail")
                )

                self.assertEqual(
                    response.status_code, 404
                )

    # AV11
    def test_11_submit_form_renders(self):
        self.login(self.student2.user)

        response = self.client.get(
            reverse(
                "applications:submit",
                kwargs={
                    "opportunity_id":
                    self.opportunity1.pk
                },
            )
        )

        self.assertEqual(response.status_code, 200)

    # AV12
    def test_12_submit_application_via_post(self):
        self.login(self.student2.user)

        response = self.client.post(
            reverse(
                "applications:submit",
                kwargs={
                    "opportunity_id":
                    self.opportunity1.pk
                },
            ),
            {"cover_note": "Application from view"},
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Application.objects.filter(
                student=self.student2,
                opportunity=self.opportunity1,
                status=S.SUBMITTED,
            ).exists()
        )

    # AV13
    def test_13_duplicate_submission_rejected(self):
        self.login(self.student1.user)

        response = self.client.post(
            reverse(
                "applications:submit",
                kwargs={
                    "opportunity_id":
                    self.opportunity1.pk
                },
            ),
            {"cover_note": "Duplicate"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.context["form"].non_field_errors()
        )
        self.assertEqual(Application.objects.count(), 1)

    # AV14
    def test_14_withdraw_requires_post(self):
        self.login(self.student1.user)

        response = self.client.get(
            self.url("withdraw")
        )

        self.assertEqual(response.status_code, 405)

    # AV15
    def test_15_accept_requires_post(self):
        self.login(self.student1.user)

        response = self.client.get(
            self.url("accept")
        )

        self.assertEqual(response.status_code, 405)

    # AV16
    def test_16_status_update_requires_post(self):
        self.login(self.company1.user)

        response = self.client.get(
            self.url("update-status")
        )

        self.assertEqual(response.status_code, 405)

    # AV17
    def test_17_student_can_withdraw_via_post(self):
        self.login(self.student1.user)

        response = self.client.post(
            self.url("withdraw"),
            {"reason": "Personal reason"},
        )

        self.assertEqual(response.status_code, 302)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status, S.WITHDRAWN
        )

    # AV18
    def test_18_outsider_cannot_withdraw(self):
        self.login(self.student2.user)

        response = self.client.post(
            self.url("withdraw"),
            {"reason": "Unauthorized"},
        )

        self.assertEqual(response.status_code, 404)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status, S.SUBMITTED
        )

    # AV19
    def test_19_employer_can_update_status(self):
        self.login(self.company1.user)

        response = self.client.post(
            self.url("update-status"),
            {
                "new_status": S.REVIEWING,
                "reason": "Reviewing candidate",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status, S.REVIEWING
        )

    # AV20
    def test_20_other_employer_cannot_update_status(self):
        self.login(self.company2.user)

        response = self.client.post(
            self.url("update-status"),
            {"new_status": S.REVIEWING},
        )

        self.assertEqual(response.status_code, 404)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status, S.SUBMITTED
        )

    # AV21
    def test_21_student_can_accept_offer(self):
        self.application.status = S.OFFERED
        self.application.save(update_fields=["status"])

        self.login(self.student1.user)

        response = self.client.post(
            self.url("accept")
        )

        self.assertEqual(response.status_code, 302)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status, S.ACCEPTED
        )

    # AV22
    def test_22_locked_user_cannot_access_application(self):
        user = self.student1.user
        self.login(user)

        user.status = UserStatus.LOCKED
        user.save(update_fields=["status"])

        response = self.client.get(self.url("detail"))

        self.assertIn(
            response.status_code,
            [302, 403],
        )

    # AV23
    def test_23_missing_cv_returns_404(self):
        self.login(self.student1.user)

        response = self.client.get(
            self.url("download-cv")
        )

        self.assertEqual(response.status_code, 404)

    # AV24
    def test_24_cv_snapshot_is_independent(self):
        cv, application = self.submit_with_cv()

        self.assertNotEqual(
            cv.file.name,
            application.cv_file_snapshot.name,
        )

        with application.cv_file_snapshot.open("rb") as f:
            self.assertEqual(f.read(), PDF_CONTENT)

        original_name = cv.file.name

        cv.file.save(
            "updated_cv.pdf",
            ContentFile(b"Updated CV"),
            save=True,
        )

        cv.file.storage.delete(original_name)

        with application.cv_file_snapshot.open("rb") as f:
            self.assertEqual(f.read(), PDF_CONTENT)

    # AV25
    def test_25_student_can_download_owned_cv(self):
        cv, application = self.submit_with_cv()
        self.login(self.student2.user)

        response = self.client.get(
            self.url("download-cv", application.pk)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/pdf",
        )

        content = b"".join(response.streaming_content)
        response.close()

        self.assertEqual(content, PDF_CONTENT)

    # AV26
    def test_26_employer_can_download_owned_cv(self):
        cv, application = self.submit_with_cv()
        self.login(self.company2.user)

        response = self.client.get(
            self.url("download-cv", application.pk)
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

        content = b"".join(response.streaming_content)
        response.close()

        self.assertEqual(content, PDF_CONTENT)

    # AV27
    def test_27_outsiders_cannot_download_cv(self):
        cv, application = self.submit_with_cv()

        for user in [
            self.student1.user,
            self.company1.user,
        ]:
            with self.subTest(user=user.email):
                self.login(user)

                response = self.client.get(
                    self.url(
                        "download-cv",
                        application.pk,
                    )
                )

                self.assertEqual(
                    response.status_code, 404
                )

    # AV28
    def test_28_other_students_cv_cannot_be_selected(self):
        cv = self.create_cv(self.student1)
        self.login(self.student2.user)

        response = self.client.post(
            reverse(
                "applications:submit",
                kwargs={
                    "opportunity_id":
                    self.opportunity2.pk
                },
            ),
            {
                "cv": cv.pk,
                "cover_note": "Invalid CV selection",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "cv",
            response.context["form"].errors,
        )
        self.assertEqual(Application.objects.count(), 1)

    # AV29
    def test_29_private_cv_not_served_directly(self):
        cv, application = self.submit_with_cv()

        for user in [
            None,
            self.student1.user,
            self.company1.user,
        ]:
            with self.subTest(user=user):
                self.client.logout()

                if user:
                    self.login(user)

                response = self.client.get(
                    application.cv_file_snapshot.url
                )

                self.assertIn(
                    response.status_code,
                    [302, 403, 404],
                )

    # AV30
    def test_30_snapshot_cleanup_on_failed_submission(self):
        cv = self.create_cv(self.student2)

        with patch(
            "apps.applications.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                submit_application(
                    actor=self.student2.user,
                    opportunity_id=self.opportunity2.pk,
                    cv_id=cv.pk,
                )

        self.assertEqual(Application.objects.count(), 1)

        from pathlib import Path

        snapshot_dir = (
            Path(self.media_dir.name)
            / "applications"
            / "cv"
        )

        self.assertEqual(
            list(snapshot_dir.rglob("*.pdf")),
            [],
        )

        self.assertTrue(
            cv.file.storage.exists(cv.file.name)
        )


class NotificationViewTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()

        cls.user1 = data["student1"].user
        cls.user2 = data["company1"].user
        cls.admin = data["admin"]

        cls.notification1 = create_notification(
            recipient=cls.user1,
            title="Student notification",
            body="Test notification for student",
        )

        cls.notification2 = create_notification(
            recipient=cls.user2,
            title="Employer notification",
            body="Test notification for employer",
        )

    def setUp(self):
        self.client.force_login(self.user1)

    # NV01
    def test_01_notification_list_renders(self):
        response = self.client.get(
            reverse("notifications:list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.notification1,
            response.context["notifications"],
        )
        self.assertNotIn(
            self.notification2,
            response.context["notifications"],
        )

    # NV02
    def test_02_unread_count_endpoint(self):
        response = self.client.get(
            reverse("notifications:unread-count")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"unread_count": 1, "latest_unread": {
                "id": self.notification1.pk, "title": self.notification1.title,
                "body": self.notification1.body, "type": self.notification1.type,
            }},
        )

    # NV03
    def test_03_mark_owned_notification_as_read(self):
        response = self.client.post(
            reverse(
                "notifications:mark-read",
                kwargs={"pk": self.notification1.pk},
            )
        )

        self.assertEqual(response.status_code, 302)

        self.notification1.refresh_from_db()
        self.assertIsNotNone(
            self.notification1.read_at
        )

    # NV04
    def test_04_cannot_mark_other_notification(self):
        response = self.client.post(
            reverse(
                "notifications:mark-read",
                kwargs={"pk": self.notification2.pk},
            )
        )

        self.assertEqual(response.status_code, 404)

        self.notification2.refresh_from_db()
        self.assertIsNone(
            self.notification2.read_at
        )

    # NV05
    def test_05_mark_read_requires_post(self):
        response = self.client.get(
            reverse(
                "notifications:mark-read",
                kwargs={"pk": self.notification1.pk},
            )
        )

        self.assertEqual(response.status_code, 405)

    # NV06
    def test_06_mark_all_requires_post(self):
        response = self.client.get(
            reverse("notifications:mark-all-read")
        )

        self.assertEqual(response.status_code, 405)

    # NV07
    def test_07_mark_all_only_affects_current_user(self):
        response = self.client.post(
            reverse("notifications:mark-all-read")
        )

        self.assertEqual(response.status_code, 302)

        self.notification1.refresh_from_db()
        self.notification2.refresh_from_db()

        self.assertIsNotNone(
            self.notification1.read_at
        )
        self.assertIsNone(
            self.notification2.read_at
        )

    # NV08
    def test_08_anonymous_user_redirected(self):
        self.client.logout()

        response = self.client.get(
            reverse("notifications:list")
        )

        self.assertEqual(response.status_code, 302)

    # NV09
    def test_09_employer_notification_list(self):
        self.client.force_login(self.user2)

        response = self.client.get(
            reverse("notifications:list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.notification2,
            response.context["notifications"],
        )
        self.assertNotIn(
            self.notification1,
            response.context["notifications"],
        )

    # NV10
    def test_10_admin_cannot_access_participant_notifications(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["notifications"]), [])
        self.assertEqual(self.client.post(reverse("notifications:mark-read", args=[self.notification1.pk])).status_code, 404)
