from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.catalogs.models import Skill
from .models import StudentProfile, StudentCV, StudentSkill, Preference

class StudentTests(TestCase):
    def setUp(self):
        self.student = StudentProfile.objects.create(user=get_user_model().objects.create_user(email='student@example.com', role='STUDENT'), full_name='Student')
    def test_current_cv(self):
        StudentCV.objects.create(student=self.student, title='CV', file='a.pdf', is_current=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentCV.objects.create(student=self.student, title='CV2', file='b.pdf', is_current=True)
    def test_skill_level(self):
        skill = Skill.objects.create(name='Python', category='IT')
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentSkill.objects.create(student=self.student, skill=skill, level=6)
    def test_preference(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Preference.objects.create(student=self.student)
        Preference.objects.create(student=self.student, mode='REMOTE')
        Preference.objects.create(student=self.student, location='Da Nang')
