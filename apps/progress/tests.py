from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.applications.models import Application
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile
from apps.opportunities.models import Opportunity
from .models import Progress, Evaluation


class ProgressTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        student = StudentProfile.objects.create(user=User.objects.create_user(email='b6student@example.com', role='STUDENT'), full_name='Student')
        cls.reviewer = User.objects.create_user(email='b6company@example.com', role='EMPLOYER')
        company = CompanyProfile.objects.create(user=cls.reviewer, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email=cls.reviewer.email)
        position = Position.objects.create(name='Developer', field='IT')
        opp = Opportunity.objects.create(company=company, position=position, title='Intern')
        cls.application = Application.objects.create(student=student, opportunity=opp, status='IN_PROGRESS')
        cls.other = Application.objects.create(student=student, opportunity=Opportunity.objects.create(company=company, position=position, title='Other'))
        cls.progress = Progress.objects.create(application=cls.application, report_date=date(2026,12,5), content='Report', progress_percent=50)

    def test_progress_valid(self):
        self.progress.full_clean()

    def test_progress_percent_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Progress.objects.filter(pk=self.progress.pk).update(progress_percent=101)

    def test_progress_requires_active_application(self):
        with self.assertRaises(ValidationError):
            Progress(application=self.other, report_date=date(2026,12,5), content='Report', progress_percent=0).full_clean()

    def test_evaluation_same_application(self):
        with self.assertRaises(ValidationError):
            Evaluation(application=self.other, progress=self.progress, reviewer=self.reviewer, comment='Review').full_clean()

    def test_one_final(self):
        Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Final', is_final=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Again', is_final=True)

    def test_score_range(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Review', score=101)
