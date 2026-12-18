from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile
from apps.opportunities.models import Opportunity
from apps.messaging.models import Message
from apps.interviews.models import Interview
from .models import Application, ApplicationHistory

class ApplicationDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.student_user = User.objects.create_user(email='b5student@example.com', role='STUDENT')
        cls.company_user = User.objects.create_user(email='b5company@example.com', role='EMPLOYER')
        cls.other = User.objects.create_user(email='b5other@example.com', role='STUDENT')
        cls.student = StudentProfile.objects.create(user=cls.student_user, full_name='Student')
        company = CompanyProfile.objects.create(user=cls.company_user, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email='b5company@example.com')
        position = Position.objects.create(name='Developer', field='IT')
        cls.opp = Opportunity.objects.create(company=company, position=position, title='Intern')
        cls.application = Application.objects.create(student=cls.student, opportunity=cls.opp)
    def test_unique_application(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(student=self.student, opportunity=self.opp)
    def test_withdrawn_attempts_allow_new_application_but_not_two_current(self):
        self.application.status = 'WITHDRAWN'
        self.application.save(update_fields=['status'])
        Application.objects.create(student=self.student, opportunity=self.opp, status='WITHDRAWN')
        current = Application.objects.create(student=self.student, opportunity=self.opp)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(student=self.student, opportunity=self.opp)
        self.assertEqual(Application.objects.filter(student=self.student, opportunity=self.opp).count(), 3)
        self.assertEqual(current.status, 'SUBMITTED')
    def test_invalid_status(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.filter(pk=self.application.pk).update(status='INVALID')
    def test_protect_opportunity(self):
        with self.assertRaises(ProtectedError):
            self.opp.delete()
    def test_history_append_only(self):
        history = ApplicationHistory.objects.create(application=self.application, actor=self.student_user, to_status='SUBMITTED')
        with self.assertRaises(ValidationError):
            history.save()
        with self.assertRaises(ValidationError):
            history.delete()
        with self.assertRaises(ValidationError):
            ApplicationHistory.objects.filter(pk=history.pk).update(reason='changed')
    def test_message_parties(self):
        msg = Message(application=self.application, sender=self.student_user, recipient=self.company_user, body='Hello')
        msg.full_clean()
        msg.save()
        msg.recipient = self.other
        with self.assertRaises(ValidationError):
            msg.full_clean()
    def test_message_same_party_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Message.objects.create(application=self.application, sender=self.student_user, recipient=self.student_user, body='Hello')
    def test_interview_valid(self):
        now = timezone.now()
        interview = Interview(application=self.application, starts_at=now, ends_at=now+timedelta(hours=1), mode='ONLINE', location_or_link='https://example.com')
        interview.full_clean()
        interview.save()
    def test_interview_invalid_time(self):
        now = timezone.now()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Interview.objects.create(application=self.application, starts_at=now, ends_at=now, mode='ONLINE', location_or_link='https://example.com')
