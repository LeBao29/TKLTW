
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from apps.applications.models import (
    Application,
    ApplicationStatus,
    ApplicationHistory,
)
from apps.applications.test_helpers import (
    create_shared_test_data,
    create_test_application,
)
from apps.notifications.models import Notification, NotificationType

from .models import Interview, InterviewMode, InterviewStatus
from .services import (
    schedule_interview,
    update_interview_status,
    get_interviews,
)


class InterviewWorkflowTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()

        cls.application = cls.data["application1"]
        cls.application.status = ApplicationStatus.REVIEWING
        cls.application.save(update_fields=["status"])

        cls.student = cls.data["student1"].user
        cls.employer = cls.data["company1"].user
        cls.other_student = cls.data["student2"].user
        cls.other_employer = cls.data["company2"].user
        cls.admin = cls.data["admin"]

    def schedule(self, actor=None, **extra):
        start = timezone.now() + timedelta(days=2)

        defaults = {
            "actor": actor or self.employer,
            "application_id": self.application.pk,
            "starts_at": start,
            "ends_at": start + timedelta(hours=1),
            "mode": InterviewMode.ONLINE,
            "location_or_link": "https://example.com/meeting",
        }

        defaults.update(extra)

        return schedule_interview(**defaults)

    def update(self, interview, status, actor=None):
        return update_interview_status(
            actor=actor or self.student,
            application_id=self.application.pk,
            interview_id=interview.pk,
            new_status=status,
        )

    def list_url(self):
        return reverse(
            "interviews:list",
            kwargs={"application_id": self.application.pk},
        )

    def schedule_url(self):
        return reverse(
            "interviews:schedule",
            kwargs={"application_id": self.application.pk},
        )

    def status_url(self, interview):
        return reverse(
            "interviews:update-status",
            kwargs={
                "application_id": self.application.pk,
                "interview_id": interview.pk,
            },
        )

    def valid_form_data(self):
        start = timezone.localtime(
            timezone.now() + timedelta(days=2)
        )

        return {
            "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
            "mode": InterviewMode.ONLINE,
            "location_or_link": "https://example.com/meeting",
        }

    # ========================================
    # SERVICE TESTS
    # ========================================

    def test_01_schedule_success(self):
        interview = self.schedule()

        self.assertEqual(
            interview.status,
            InterviewStatus.PENDING,
        )

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            ApplicationStatus.INTERVIEW,
        )

    def test_02_application_history_created(self):
        self.schedule()

        history = ApplicationHistory.objects.get(
            application=self.application,
        )

        self.assertEqual(
            history.from_status,
            ApplicationStatus.REVIEWING,
        )

        self.assertEqual(
            history.to_status,
            ApplicationStatus.INTERVIEW,
        )

    def test_03_student_notification_created(self):
        self.schedule()

        notification = Notification.objects.get(
            recipient=self.student,
            type=NotificationType.INTERVIEW,
        )

        self.assertEqual(
            notification.target_url,
            self.list_url(),
        )

    def test_04_student_cannot_schedule(self):
        with self.assertRaises(PermissionDenied):
            self.schedule(actor=self.student)

    def test_05_other_employer_cannot_schedule(self):
        with self.assertRaises(Application.DoesNotExist):
            self.schedule(actor=self.other_employer)

    def test_06_admin_cannot_schedule(self):
        with self.assertRaises(PermissionDenied):
            self.schedule(actor=self.admin)

    def test_07_invalid_application_status(self):
        self.application.status = ApplicationStatus.WITHDRAWN
        self.application.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.schedule()

    def test_08_past_time_rejected(self):
        start = timezone.now() - timedelta(days=1)

        with self.assertRaises(ValidationError):
            self.schedule(
                starts_at=start,
                ends_at=start + timedelta(hours=1),
            )

    def test_start_only_interview_can_complete_after_start(self):
        interview = self.schedule(ends_at=None)
        self.assertIsNone(interview.ends_at)
        self.update(interview, InterviewStatus.CONFIRMED)
        Interview.objects.filter(pk=interview.pk).update(
            starts_at=timezone.now() - timedelta(minutes=1),
        )
        self.update(interview, InterviewStatus.COMPLETED, actor=self.employer)
        interview.refresh_from_db()
        self.assertEqual(interview.status, InterviewStatus.COMPLETED)
        self.assertIsNone(interview.ends_at)

    def test_09_invalid_time_range(self):
        start = timezone.now() + timedelta(days=2)

        with self.assertRaises(ValidationError):
            self.schedule(
                starts_at=start,
                ends_at=start,
            )

    def test_10_invalid_online_link(self):
        with self.assertRaises(ValidationError):
            self.schedule(
                location_or_link="javascript:alert(1)",
            )

    def test_11_offline_interview(self):
        interview = self.schedule(
            mode=InterviewMode.OFFLINE,
            location_or_link="Test Office, Da Nang",
        )

        self.assertEqual(
            interview.mode,
            InterviewMode.OFFLINE,
        )

    def test_12_duplicate_active_interview_rejected(self):
        self.schedule()

        with self.assertRaises(ValidationError):
            self.schedule()

        self.assertEqual(Interview.objects.count(), 1)

    def test_13_student_confirms(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CONFIRMED,
        )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CONFIRMED,
        )

    def test_14_student_declines(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.DECLINED,
        )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.DECLINED,
        )

    def test_15_response_notifies_employer(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CONFIRMED,
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.employer,
                type=NotificationType.INTERVIEW,
            ).exists()
        )

    def test_16_other_student_cannot_confirm(self):
        interview = self.schedule()

        with self.assertRaises(Application.DoesNotExist):
            self.update(
                interview,
                InterviewStatus.CONFIRMED,
                actor=self.other_student,
            )

    def test_17_student_cannot_cancel(self):
        interview = self.schedule()

        with self.assertRaises(ValidationError):
            self.update(
                interview,
                InterviewStatus.CANCELLED,
            )

    def test_18_employer_cannot_confirm_for_student(self):
        interview = self.schedule()

        with self.assertRaises(ValidationError):
            self.update(
                interview,
                InterviewStatus.CONFIRMED,
                actor=self.employer,
            )

    def test_19_employer_can_cancel_pending(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CANCELLED,
            actor=self.employer,
        )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CANCELLED,
        )

    def test_20_employer_can_cancel_confirmed(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CONFIRMED,
        )

        self.update(
            interview,
            InterviewStatus.CANCELLED,
            actor=self.employer,
        )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CANCELLED,
        )

    def test_21_cannot_complete_before_start(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CONFIRMED,
        )

        with self.assertRaises(ValidationError):
            self.update(
                interview,
                InterviewStatus.COMPLETED,
                actor=self.employer,
            )

    def test_22_complete_after_start_without_waiting_for_legacy_end(self):
        interview = self.schedule()

        self.update(
            interview,
            InterviewStatus.CONFIRMED,
        )

        Interview.objects.filter(
            pk=interview.pk,
        ).update(
            starts_at=timezone.now() - timedelta(minutes=5),
            ends_at=timezone.now() + timedelta(hours=1),
        )

        self.update(
            interview,
            InterviewStatus.COMPLETED,
            actor=self.employer,
        )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.COMPLETED,
        )

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            ApplicationStatus.INTERVIEW,
        )

    def test_23_reschedule_after_decline(self):
        first = self.schedule()

        self.update(
            first,
            InterviewStatus.DECLINED,
        )

        second = self.schedule()

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(Interview.objects.count(), 2)

    def test_24_outsider_cannot_view_interviews(self):
        self.schedule()

        with self.assertRaises(Application.DoesNotExist):
            get_interviews(
                user=self.other_student,
                application_id=self.application.pk,
            )

    def test_25_schedule_rolls_back_on_notification_failure(self):
        with patch(
            "apps.interviews.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.schedule()

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            ApplicationStatus.REVIEWING,
        )

        self.assertEqual(Interview.objects.count(), 0)
        self.assertEqual(ApplicationHistory.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    def test_26_response_rolls_back_on_notification_failure(self):
        interview = self.schedule()

        with patch(
            "apps.interviews.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.update(
                    interview,
                    InterviewStatus.CONFIRMED,
                )

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.PENDING,
        )

    # ========================================
    # VIEW AND SECURITY TESTS
    # ========================================

    def test_27_anonymous_redirected(self):
        response = self.client.get(self.list_url())
        self.assertEqual(response.status_code, 302)

    def test_28_student_list_page(self):
        self.schedule()
        self.client.force_login(self.student)

        response = self.client.get(self.list_url())

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "interviews/list.html",
        )

    def test_29_employer_list_page(self):
        self.client.force_login(self.employer)

        response = self.client.get(self.list_url())

        self.assertEqual(response.status_code, 200)

    def test_30_outsider_list_denied(self):
        self.client.force_login(self.other_student)

        response = self.client.get(self.list_url())

        self.assertEqual(response.status_code, 404)

    def test_31_employer_schedule_page(self):
        self.client.force_login(self.employer)

        response = self.client.get(self.schedule_url())

        self.assertEqual(response.status_code, 200)

    def test_32_student_schedule_page_denied(self):
        self.client.force_login(self.student)

        response = self.client.get(self.schedule_url())

        self.assertEqual(response.status_code, 403)

    def test_33_employer_posts_schedule(self):
        self.client.force_login(self.employer)

        response = self.client.post(
            self.schedule_url(),
            self.valid_form_data(),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Interview.objects.count(), 1)

    def test_34_student_posts_confirmation(self):
        interview = self.schedule()

        self.client.force_login(self.student)

        response = self.client.post(
            self.status_url(interview),
            {"new_status": InterviewStatus.CONFIRMED},
        )

        self.assertEqual(response.status_code, 302)

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CONFIRMED,
        )

    def test_35_status_update_requires_post(self):
        interview = self.schedule()

        self.client.force_login(self.student)

        response = self.client.get(
            self.status_url(interview),
        )

        self.assertEqual(response.status_code, 405)

    def test_36_outsider_cannot_update_status(self):
        interview = self.schedule()

        self.client.force_login(self.other_student)

        response = self.client.post(
            self.status_url(interview),
            {"new_status": InterviewStatus.CONFIRMED},
        )

        self.assertEqual(response.status_code, 404)

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.PENDING,
        )

    def test_37_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.employer)

        response = client.post(
            self.schedule_url(),
            self.valid_form_data(),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Interview.objects.count(), 0)

    def test_38_invalid_form_does_not_save(self):
        self.client.force_login(self.employer)

        response = self.client.post(
            self.schedule_url(),
            {"mode": InterviewMode.ONLINE},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Interview.objects.count(), 0)

    def test_39_other_employer_cannot_post_schedule(self):
        self.client.force_login(self.other_employer)

        response = self.client.post(
            self.schedule_url(),
            self.valid_form_data(),
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Interview.objects.count(), 0)

    def test_40_interview_id_must_belong_to_application(self):
        other_application = create_test_application(
            student=self.data["student1"],
            opportunity=self.data["opportunity2"],
            status=ApplicationStatus.INTERVIEW,
        )

        start = timezone.now() + timedelta(days=2)

        interview = Interview.objects.create(
            application=other_application,
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            mode=InterviewMode.ONLINE,
            location_or_link="https://example.com/meeting",
        )

        self.client.force_login(self.student)

        response = self.client.post(
            self.status_url(interview),
            {"new_status": InterviewStatus.CONFIRMED},
        )

        self.assertEqual(response.status_code, 404)

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.PENDING,
        )
