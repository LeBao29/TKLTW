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
