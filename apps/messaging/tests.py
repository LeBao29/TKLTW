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

from .models import Message


class MessageModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.data = create_shared_test_data()

        cls.application = cls.data["application1"]

        cls.student_user = cls.data["student1"].user
        cls.employer_user = cls.data["company1"].user

        cls.other_student = cls.data["student2"].user
        cls.other_employer = cls.data["company2"].user

    def build_message(self, **extra):
        defaults = {
            "application": self.application,
            "sender": self.student_user,
            "recipient": self.employer_user,
            "body": "Hello, I would like to discuss the opportunity.",
        }

        defaults.update(extra)

        return Message(**defaults)

    def create_message(self, **extra):
        message = self.build_message(**extra)

        message.full_clean()
        message.save()

        return message

    # MSG01
    def test_01_student_can_send_message(self):
        message = self.create_message()

        self.assertIsNotNone(message.pk)

        self.assertEqual(
            message.application,
            self.application,
        )

        self.assertEqual(
            message.sender,
            self.student_user,
        )

        self.assertEqual(
            message.recipient,
            self.employer_user,
        )

    # MSG02
    def test_02_employer_can_reply(self):
        message = self.create_message(
            sender=self.employer_user,
            recipient=self.student_user,
            body="Thank you for your application.",
        )

        self.assertIsNotNone(message.pk)

        self.assertEqual(
            message.sender,
            self.employer_user,
        )

        self.assertEqual(
            message.recipient,
            self.student_user,
        )

    # MSG03
    def test_03_new_message_is_unread(self):
        message = self.create_message()

        self.assertIsNone(message.read_at)
        self.assertFalse(message.is_read)

    # MSG04
    def test_04_mark_message_as_read(self):
        message = self.create_message()

        message.read_at = timezone.now()
        message.save(update_fields=["read_at"])

        message.refresh_from_db()

        self.assertIsNotNone(message.read_at)
        self.assertTrue(message.is_read)

    # MSG05
    def test_05_sender_cannot_equal_recipient(self):
        message = self.build_message(
            sender=self.student_user,
            recipient=self.student_user,
        )

        with self.assertRaises(ValidationError):
            message.full_clean()

        # Check PostgreSQL constraint directly.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                message.save()

    # MSG06
    def test_06_empty_body_rejected(self):
        message = self.build_message(
            body="",
        )

        with self.assertRaises(ValidationError) as context:
            message.full_clean()

        self.assertIn(
            "body",
            context.exception.message_dict,
        )

    # MSG07
    def test_07_whitespace_body_rejected(self):
        message = self.build_message(
            body="   ",
        )

        with self.assertRaises(ValidationError) as context:
            message.full_clean()

        self.assertIn(
            "body",
            context.exception.message_dict,
        )

    # MSG08
    def test_08_unrelated_student_cannot_send(self):
        message = self.build_message(
            sender=self.other_student,
            recipient=self.employer_user,
        )

        with self.assertRaises(ValidationError) as context:
            message.full_clean()

        self.assertIn(
            "sender",
            context.exception.message_dict,
        )

    # MSG09
    def test_09_unrelated_employer_cannot_send(self):
        message = self.build_message(
            sender=self.other_employer,
            recipient=self.student_user,
        )

        with self.assertRaises(ValidationError) as context:
            message.full_clean()

        self.assertIn(
            "sender",
            context.exception.message_dict,
        )

    # MSG10
    def test_10_unrelated_recipient_rejected(self):
        message = self.build_message(
            recipient=self.other_employer,
        )

        with self.assertRaises(ValidationError) as context:
            message.full_clean()

        self.assertIn(
            "recipient",
            context.exception.message_dict,
        )

    # MSG11
    def test_11_filter_messages_by_application(self):
        message1 = self.create_message()

        application2 = create_test_application(
            student=self.data["student2"],
            opportunity=self.data["opportunity2"],
        )

        message2 = self.create_message(
            application=application2,
            sender=self.other_student,
            recipient=self.other_employer,
        )

        messages = Message.objects.filter(
            application=self.application,
        )

        self.assertEqual(messages.count(), 1)
        self.assertIn(message1, messages)
        self.assertNotIn(message2, messages)

    # MSG12
    def test_12_filter_unread_messages(self):
        unread = self.create_message()

        read = self.create_message(
            read_at=timezone.now(),
        )

        reply = self.create_message(
            sender=self.employer_user,
            recipient=self.student_user,
        )

        messages = Message.objects.filter(
            recipient=self.employer_user,
            read_at__isnull=True,
        )

        self.assertEqual(messages.count(), 1)
        self.assertIn(unread, messages)
        self.assertNotIn(read, messages)
        self.assertNotIn(reply, messages)

    # MSG13
    def test_13_messages_ordered_oldest_first(self):
        now = timezone.now()

        newer = self.create_message(
            body="Newer message",
            created_at=now,
        )

        older = self.create_message(
            body="Older message",
            created_at=now - timedelta(minutes=10),
        )

        messages = list(
            Message.objects.filter(
                application=self.application,
            )
        )

        self.assertEqual(
            messages,
            [older, newer],
        )

    # MSG14
    def test_14_application_with_messages_is_protected(self):
        self.create_message()

        with self.assertRaises(ProtectedError):
            self.application.delete()

    # MSG15
    def test_15_sender_is_protected(self):
        message = self.create_message()

        with self.assertRaises(ProtectedError) as context:
            self.student_user.delete()

        self.assertIn(
            message,
            context.exception.protected_objects,
        )

    # MSG16
    def test_16_recipient_is_protected(self):
        message = self.create_message()

        with self.assertRaises(ProtectedError) as context:
            self.employer_user.delete()

        self.assertIn(
            message,
            context.exception.protected_objects,
        )