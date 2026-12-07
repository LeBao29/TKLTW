from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.students.models import StudentProfile
from apps.companies.models import CompanyProfile
from apps.catalogs.models import Position
from apps.opportunities.models import Opportunity
from .models import StudentSchedule, Availability, StudentWorkPreference, WorkSchedule


class ScheduleTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(email='schedule@example.com', role='STUDENT')
        self.student = StudentProfile.objects.create(user=user, full_name='Student')
        employer = get_user_model().objects.create_user(email='schedule-company@example.com', role='EMPLOYER')
        company = CompanyProfile.objects.create(user=employer, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email=employer.email)
        self.opp = Opportunity.objects.create(company=company, position=Position.objects.create(name='Dev', field='IT'), title='Intern')
        self.interval = dict(weekday=0, start_time=1380, end_time=1440, valid_from=date(2030,1,1), valid_to=date(2030,2,1))

    def test_midnight_boundary(self):
        obj = StudentSchedule(student=self.student, **self.interval)
        obj.full_clean()
        obj.save()

    def test_invalid_intervals(self):
        for changes in ({'weekday':7}, {'start_time':1440}, {'end_time':1441}, {'end_time':1380}, {'valid_to':date(2029,1,1)}):
            with self.subTest(changes=changes):
                values = self.interval | changes
                with self.assertRaises(ValidationError):
                    StudentSchedule(student=self.student, **values).full_clean()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    StudentSchedule.objects.create(student=self.student, **values)

    def test_duplicate_schedule(self):
        StudentSchedule.objects.create(student=self.student, **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentSchedule.objects.create(student=self.student, **self.interval)

    def test_availability(self):
        for kind in ('BUSY', 'FREE'):
            Availability.objects.create(student=self.student, kind=kind, **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Availability.objects.create(student=self.student, kind='FREE', **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Availability.objects.create(student=self.student, kind='BAD', **self.interval)

    def test_work_preference(self):
        values = dict(student=self.student, max_hours_per_week=168, available_from=date(2030,1,1), available_to=date(2030,2,1))
        obj = StudentWorkPreference.objects.create(**values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentWorkPreference.objects.create(**values)
        for changes in ({'max_hours_per_week':0}, {'max_hours_per_week':169}, {'available_to':date(2029,1,1)}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                StudentWorkPreference.objects.filter(pk=obj.pk).update(**changes)

    def test_work_schedule(self):
        obj = WorkSchedule.objects.create(opportunity=self.opp, **self.interval)
        self.assertTrue(obj.mandatory)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WorkSchedule.objects.create(opportunity=self.opp, mandatory=False, **self.interval)
        self.opp.delete()
        self.assertFalse(WorkSchedule.objects.filter(pk=obj.pk).exists())
