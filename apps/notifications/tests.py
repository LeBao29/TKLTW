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


class NotificationBellTests(TestCase):
    def test_all_roles_have_private_bell_and_can_read_notifications(self):
        from django.urls import reverse
        from .models import Notification
        User = get_user_model()
        users = [User.objects.create_user(email=f"bell-{role}@example.com", role=role, status="ACTIVE")
                 for role in ("STUDENT", "EMPLOYER", "ADMIN")]
        notes = [create_notification(user, title=f"Private {user.role}", body="A new message") for user in users]
        self.assertNotContains(self.client.get(reverse("public-home")), "data-notification-bell")
        for user, note in zip(users, notes):
            self.client.force_login(user)
            with self.subTest(role=user.role):
                for name in ("public-home", "search:opportunity_search", "companies:public-list", "notifications:list"):
                    response = self.client.get(reverse(name))
                    self.assertContains(response, "data-notification-bell")
                response = self.client.get(reverse("notifications:unread-count"))
                self.assertEqual(response.json()["latest_unread"]["id"], note.pk)
                self.assertEqual(response.json()["unread_count"], 1)
                self.assertIn("no-store", response["Cache-Control"])
                other = next(n for n in notes if n.pk != note.pk)
                self.assertEqual(self.client.post(reverse("notifications:mark-read", args=[other.pk])).status_code, 404)
                self.assertEqual(self.client.post(reverse("notifications:mark-read", args=[note.pk])).status_code, 302)
                self.assertEqual(self.client.get(reverse("notifications:unread-count")).json(),
                                 {"unread_count": 0, "latest_unread": None})
        self.assertEqual(Notification.objects.filter(read_at__isnull=True).count(), 0)
