from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile
from apps.opportunities.models import Opportunity
from .models import Favorite


class FavoriteTests(TestCase):
    def test_unique_and_cascade(self):
        User = get_user_model()
        student = StudentProfile.objects.create(user=User.objects.create_user(email='favstudent@example.com', role='STUDENT'), full_name='Student')
        company = CompanyProfile.objects.create(user=User.objects.create_user(email='favcompany@example.com', role='EMPLOYER'), name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email='favcompany@example.com')
        position = Position.objects.create(name='Developer', field='IT')
        opp = Opportunity.objects.create(company=company, position=position, title='Intern')
        Favorite.objects.create(student=student, opportunity=opp)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Favorite.objects.create(student=student, opportunity=opp)
        opp.delete()
        self.assertFalse(Favorite.objects.filter(student=student).exists())
