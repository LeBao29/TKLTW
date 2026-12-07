from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from apps.applications.test_helpers import (
    create_shared_test_data,
    create_test_application,
)

from .models import (
    Interview,
    InterviewMode,
    InterviewStatus,
)


class InterviewModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.data = create_shared_test_data()
        cls.application = cls.data["application1"]

    def build_interview(self, **extra):
        starts_at = timezone.now() + timedelta(days=3)

        defaults = {
            "application": self.application,
            "starts_at": starts_at,
            "ends_at": starts_at + timedelta(hours=1),
            "mode": InterviewMode.ONLINE,
            "location_or_link": "https://example.com/interview",
        }

        defaults.update(extra)

        return Interview(**defaults)

    def create_interview(self, **extra):
        interview = self.build_interview(**extra)

        interview.full_clean()
        interview.save()

        return interview

    # INT01
    def test_01_create_valid_interview(self):
        interview = self.create_interview()

        self.assertIsNotNone(interview.pk)

        self.assertEqual(
            interview.application,
            self.application,
        )

        self.assertGreater(
            interview.ends_at,
            interview.starts_at,
        )

    # INT02
    def test_02_default_status_is_pending(self):
        interview = self.create_interview()

        self.assertEqual(
            interview.status,
            InterviewStatus.PENDING,
        )

    # INT03
    def test_03_create_online_interview(self):
        interview = self.create_interview(
            mode=InterviewMode.ONLINE,
            location_or_link="https://example.com/meeting",
        )

        self.assertEqual(
            interview.mode,
            InterviewMode.ONLINE,
        )

        self.assertEqual(
            interview.location_or_link,
            "https://example.com/meeting",
        )

    # INT04
    def test_04_create_offline_interview(self):
        interview = self.create_interview(
            mode=InterviewMode.OFFLINE,
            location_or_link="Test Office, Da Nang",
        )

        self.assertEqual(
            interview.mode,
            InterviewMode.OFFLINE,
        )

        self.assertEqual(
            interview.location_or_link,
            "Test Office, Da Nang",
        )

    # INT05
    def test_05_end_before_start_rejected(self):
        starts_at = timezone.now() + timedelta(days=3)

        interview = self.build_interview(
            starts_at=starts_at,
            ends_at=starts_at - timedelta(hours=1),
        )

        with self.assertRaises(ValidationError):
            interview.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                interview.save()

    # INT06
    def test_06_equal_start_end_rejected(self):
        starts_at = timezone.now() + timedelta(days=3)

        interview = self.build_interview(
            starts_at=starts_at,
            ends_at=starts_at,
        )

        with self.assertRaises(ValidationError):
            interview.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                interview.save()

    # INT07
    def test_07_invalid_mode_rejected(self):
        interview = self.build_interview(
            mode="INVALID_MODE",
        )

        with self.assertRaises(ValidationError):
            interview.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                interview.save()

    # INT08
    def test_08_invalid_status_rejected(self):
        interview = self.build_interview(
            status="INVALID_STATUS",
        )

        with self.assertRaises(ValidationError):
            interview.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                interview.save()

    # INT09
    def test_09_all_valid_interview_statuses(self):
        valid_statuses = [
            InterviewStatus.PENDING,
            InterviewStatus.CONFIRMED,
            InterviewStatus.DECLINED,
            InterviewStatus.CANCELLED,
            InterviewStatus.COMPLETED,
        ]

        for status in valid_statuses:
            with self.subTest(status=status):
                interview = self.create_interview(
                    status=status,
                )

                interview.refresh_from_db()

                self.assertEqual(
                    interview.status,
                    status,
                )

        self.assertEqual(
            Interview.objects.count(),
            5,
        )

    # INT10
    def test_10_empty_location_rejected(self):
        interview = self.build_interview(
            location_or_link="",
        )

        with self.assertRaises(ValidationError) as context:
            interview.full_clean()

        self.assertIn(
            "location_or_link",
            context.exception.message_dict,
        )

    # INT11
    def test_11_whitespace_location_rejected(self):
        interview = self.build_interview(
            location_or_link="   ",
        )

        with self.assertRaises(ValidationError) as context:
            interview.full_clean()

        self.assertIn(
            "location_or_link",
            context.exception.message_dict,
        )

    # INT12
    def test_12_save_confirmed_status(self):
        interview = self.create_interview()

        interview.status = InterviewStatus.CONFIRMED
        interview.full_clean()
        interview.save(update_fields=["status"])

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CONFIRMED,
        )

    # INT13
    def test_13_save_declined_status(self):
        interview = self.create_interview()

        interview.status = InterviewStatus.DECLINED
        interview.full_clean()
        interview.save(update_fields=["status"])

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.DECLINED,
        )

    # INT14
    def test_14_save_cancelled_status(self):
        interview = self.create_interview()

        interview.status = InterviewStatus.CANCELLED
        interview.full_clean()
        interview.save(update_fields=["status"])

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.CANCELLED,
        )

    # INT15
    def test_15_save_completed_status(self):
        interview = self.create_interview(
            status=InterviewStatus.CONFIRMED,
        )

        interview.status = InterviewStatus.COMPLETED
        interview.full_clean()
        interview.save(update_fields=["status"])

        interview.refresh_from_db()

        self.assertEqual(
            interview.status,
            InterviewStatus.COMPLETED,
        )

    # INT16
    def test_16_filter_interviews_by_application(self):
        interview1 = self.create_interview()

        application2 = create_test_application(
            student=self.data["student2"],
            opportunity=self.data["opportunity2"],
        )

        interview2 = self.create_interview(
            application=application2,
        )

        interviews = Interview.objects.filter(
            application=self.application,
        )

        self.assertEqual(interviews.count(), 1)
        self.assertIn(interview1, interviews)
        self.assertNotIn(interview2, interviews)

    # INT17
    def test_17_interviews_ordered_by_start_time(self):
        now = timezone.now()

        later_start = now + timedelta(days=5)
        earlier_start = now + timedelta(days=2)

        later = self.create_interview(
            starts_at=later_start,
            ends_at=later_start + timedelta(hours=1),
        )

        earlier = self.create_interview(
            starts_at=earlier_start,
            ends_at=earlier_start + timedelta(hours=1),
        )

        interviews = list(
            Interview.objects.filter(
                application=self.application,
            )
        )

        self.assertEqual(
            interviews,
            [earlier, later],
        )

    # INT18
    def test_18_application_with_interviews_is_protected(self):
        self.create_interview()

        with self.assertRaises(ProtectedError):
            self.application.delete()