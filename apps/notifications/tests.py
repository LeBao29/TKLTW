from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from .services import create_notification


class NotificationTests(TestCase):
    def test_create_notification(self):
        user = get_user_model().objects.create_user(email='b6notify@example.com', role='STUDENT')
        notification = create_notification(user, 'REPORT_REPLY', 'Title', 'Body')
        notification.refresh_from_db()
        self.assertEqual(notification.recipient_id, user.pk)
        self.assertEqual(notification.target_url, '')
        self.assertIsNone(notification.read_at)

    def test_blank_title(self):
        user = get_user_model().objects.create_user(email='b6blank@example.com', role='STUDENT')
        with self.assertRaises(ValidationError):
            create_notification(user, 'REPORT_REPLY', ' ', 'Body')


# Thu An model regression coverage
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.applications.test_helpers import create_test_user

from .models import Notification, NotificationType


class NotificationModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user1 = create_test_user(
            email="notification1@example.com",
        )

        cls.user2 = create_test_user(
            email="notification2@example.com",
        )

    def create_notification(self, **extra):
        defaults = {
            "recipient": self.user1,
            "type": NotificationType.APPLICATION,
            "title": "Application status updated",
            "body": "Your application is being reviewed.",
        }

        defaults.update(extra)

        return Notification.objects.create(**defaults)

    # NOT01
    def test_01_create_valid_notification(self):
        notification = self.create_notification()

        self.assertIsNotNone(notification.pk)

        self.assertEqual(
            notification.recipient,
            self.user1,
        )

        self.assertEqual(
            notification.type,
            NotificationType.APPLICATION,
        )

        self.assertEqual(
            notification.title,
            "Application status updated",
        )

    # NOT02
    def test_02_default_notification_type(self):
        notification = Notification.objects.create(
            recipient=self.user1,
            title="System notification",
            body="System message",
        )

        self.assertEqual(
            notification.type,
            NotificationType.SYSTEM,
        )

    # NOT03
    def test_03_new_notification_is_unread(self):
        notification = self.create_notification()

        self.assertIsNone(notification.read_at)
        self.assertFalse(notification.is_read)

    # NOT04
    def test_04_mark_notification_as_read(self):
        notification = self.create_notification()

        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])

        notification.refresh_from_db()

        self.assertIsNotNone(notification.read_at)
        self.assertTrue(notification.is_read)

    # NOT05
    def test_05_mark_notification_as_unread(self):
        notification = self.create_notification(
            read_at=timezone.now(),
        )

        self.assertTrue(notification.is_read)

        notification.read_at = None
        notification.save(update_fields=["read_at"])

        notification.refresh_from_db()

        self.assertIsNone(notification.read_at)
        self.assertFalse(notification.is_read)

    # NOT06
    def test_06_all_valid_notification_types(self):
        valid_types = [
            NotificationType.APPLICATION,
            NotificationType.MESSAGE,
            NotificationType.INTERVIEW,
            NotificationType.PROGRESS,
            NotificationType.EVALUATION,
            NotificationType.SYSTEM,
        ]

        for notification_type in valid_types:
            with self.subTest(type=notification_type):
                notification = self.create_notification(
                    type=notification_type,
                )

                notification.refresh_from_db()

                self.assertEqual(
                    notification.type,
                    notification_type,
                )

        self.assertEqual(
            Notification.objects.count(),
            6,
        )

    # NOT07
    def test_07_invalid_notification_type_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_notification(
                    type="INVALID_TYPE",
                )

    # NOT08
    def test_08_target_url_is_optional(self):
        notification = self.create_notification()

        self.assertEqual(
            notification.target_url,
            "",
        )

    # NOT09
    def test_09_target_url_saved_correctly(self):
        notification = self.create_notification(
            target_url="/applications/1/",
        )

        notification.refresh_from_db()

        self.assertEqual(
            notification.target_url,
            "/applications/1/",
        )

    # NOT10
    def test_10_filter_notifications_by_recipient(self):
        notification1 = self.create_notification(
            recipient=self.user1,
        )

        notification2 = self.create_notification(
            recipient=self.user2,
        )

        notifications = Notification.objects.filter(
            recipient=self.user1,
        )

        self.assertEqual(notifications.count(), 1)

        self.assertIn(
            notification1,
            notifications,
        )

        self.assertNotIn(
            notification2,
            notifications,
        )

    # NOT11
    def test_11_filter_unread_notifications(self):
        unread = self.create_notification(
            read_at=None,
        )

        read = self.create_notification(
            read_at=timezone.now(),
        )

        notifications = Notification.objects.filter(
            recipient=self.user1,
            read_at__isnull=True,
        )

        self.assertEqual(notifications.count(), 1)
        self.assertIn(unread, notifications)
        self.assertNotIn(read, notifications)

    # NOT12
    def test_12_notifications_ordered_newest_first(self):
        now = timezone.now()

        older = self.create_notification(
            title="Older notification",
            created_at=now - timedelta(days=1),
        )

        newer = self.create_notification(
            title="Newer notification",
            created_at=now,
        )

        notifications = list(
            Notification.objects.filter(
                recipient=self.user1,
            )
        )

        self.assertEqual(
            notifications,
            [newer, older],
        )

    # NOT13
    def test_13_notifications_deleted_with_recipient(self):
        notification = self.create_notification(
            recipient=self.user1,
        )

        other_notification = self.create_notification(
            recipient=self.user2,
        )

        notification_id = notification.pk

        self.user1.delete()

        self.assertFalse(
            Notification.objects.filter(
                pk=notification_id,
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=other_notification.pk,
            ).exists()
        )

    # NOT14
    def test_14_notification_string_representation(self):
        notification = self.create_notification(
            title="Interview invitation",
        )

        self.assertEqual(
            str(notification),
            "Interview invitation",
        )