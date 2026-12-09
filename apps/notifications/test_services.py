
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.applications.test_helpers import create_test_user

from .models import Notification, NotificationType
from .services import (
    create_notification,
    get_user_notifications,
    get_unread_notifications,
    get_unread_count,
    mark_notification_as_read,
    mark_all_notifications_as_read,
)


class NotificationServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user1 = create_test_user(
            email="notify1@example.com"
        )
        cls.user2 = create_test_user(
            email="notify2@example.com"
        )

    def create(self, **extra):
        params = {
            "recipient": self.user1,
            "title": "Test notification",
            "body": "Notification content",
            "notification_type": NotificationType.APPLICATION,
            "target_url": "/applications/1/",
        }
        params.update(extra)
        return create_notification(**params)

    # NS01
    def test_01_create_valid_notification(self):
        notification = self.create()

        self.assertIsNotNone(notification.pk)
        self.assertEqual(notification.recipient, self.user1)
        self.assertEqual(
            notification.type,
            NotificationType.APPLICATION,
        )
        self.assertIsNone(notification.read_at)

    # NS02
    def test_02_trim_notification_content(self):
        notification = self.create(
            title="  Test title  ",
            body="  Test body  ",
            target_url="  /applications/1/  ",
        )

        self.assertEqual(notification.title, "Test title")
        self.assertEqual(notification.body, "Test body")
        self.assertEqual(
            notification.target_url,
            "/applications/1/",
        )

    # NS03
    def test_03_invalid_recipient(self):
        with self.assertRaises(ValidationError):
            self.create(recipient=None)

    # NS04
    def test_04_empty_title_rejected(self):
        with self.assertRaises(ValidationError):
            self.create(title="   ")

    # NS05
    def test_05_empty_body_rejected(self):
        with self.assertRaises(ValidationError):
            self.create(body="   ")

    # NS06
    def test_06_invalid_type_rejected(self):
        with self.assertRaises(ValidationError):
            self.create(
                notification_type="INVALID_TYPE"
            )

    # NS07
    def test_07_external_url_rejected(self):
        urls = [
            "https://example.com/",
            "http://example.com/",
            "//example.com/",
            "javascript:alert(1)",
            "applications/1/",
            "/\\example.com/",
            "/applications/\n1/",
        ]

        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValidationError):
                    self.create(target_url=url)

        self.assertEqual(Notification.objects.count(), 0)

    # NS08
    def test_08_internal_url_accepted(self):
        notification = self.create(
            target_url="/applications/10/"
        )

        self.assertEqual(
            notification.target_url,
            "/applications/10/",
        )

    # NS09
    def test_09_empty_url_accepted(self):
        notification = self.create(target_url="")
        self.assertEqual(notification.target_url, "")

    # NS10
    def test_10_notifications_are_private(self):
        notification1 = self.create()
        notification2 = self.create(
            recipient=self.user2
        )

        result = get_user_notifications(user=self.user1)

        self.assertIn(notification1, result)
        self.assertNotIn(notification2, result)
        self.assertEqual(result.count(), 1)

    # NS11
    def test_11_newest_notification_first(self):
        older = self.create(title="Older")
        newer = self.create(title="Newer")

        result = list(
            get_user_notifications(user=self.user1)
        )

        self.assertEqual(result, [newer, older])

    # NS12
    def test_12_unread_count_is_correct(self):
        self.create()
        self.create()
        self.create(recipient=self.user2)

        self.assertEqual(
            get_unread_count(user=self.user1),
            2,
        )
        self.assertEqual(
            get_unread_count(user=self.user2),
            1,
        )

    # NS13
    def test_13_mark_owned_notification_as_read(self):
        notification = self.create()

        result = mark_notification_as_read(
            user=self.user1,
            notification_id=notification.pk,
        )

        self.assertIsNotNone(result.read_at)

        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    # NS14
    def test_14_mark_read_is_idempotent(self):
        notification = self.create()

        first = mark_notification_as_read(
            user=self.user1,
            notification_id=notification.pk,
        )

        second = mark_notification_as_read(
            user=self.user1,
            notification_id=notification.pk,
        )

        self.assertEqual(first.read_at, second.read_at)

    # NS15
    def test_15_cannot_read_other_users_notification(self):
        notification = self.create(
            recipient=self.user2
        )

        with self.assertRaises(Notification.DoesNotExist):
            mark_notification_as_read(
                user=self.user1,
                notification_id=notification.pk,
            )

        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    # NS16
    def test_16_unread_filter_after_mark_read(self):
        notification1 = self.create()
        notification2 = self.create()

        mark_notification_as_read(
            user=self.user1,
            notification_id=notification1.pk,
        )

        result = get_unread_notifications(
            user=self.user1
        )

        self.assertNotIn(notification1, result)
        self.assertIn(notification2, result)
        self.assertEqual(result.count(), 1)

    # NS17
    def test_17_mark_all_only_affects_owner(self):
        self.create()
        self.create()

        other = self.create(
            recipient=self.user2
        )

        updated = mark_all_notifications_as_read(
            user=self.user1
        )

        self.assertEqual(updated, 2)
        self.assertEqual(
            get_unread_count(user=self.user1),
            0,
        )

        other.refresh_from_db()
        self.assertIsNone(other.read_at)

    # NS18
    def test_18_mark_all_is_idempotent(self):
        self.create()

        first = mark_all_notifications_as_read(
            user=self.user1
        )

        second = mark_all_notifications_as_read(
            user=self.user1
        )

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)

    # NS19
    def test_19_empty_notification_list(self):
        self.assertEqual(
            get_user_notifications(
                user=self.user1
            ).count(),
            0,
        )

        self.assertEqual(
            get_unread_count(user=self.user1),
            0,
        )

    # NS20
    def test_20_nonexistent_notification(self):
        with self.assertRaises(Notification.DoesNotExist):
            mark_notification_as_read(
                user=self.user1,
                notification_id=999999,
            )
