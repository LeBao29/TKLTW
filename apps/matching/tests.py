from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.students.models import StudentProfile
from apps.companies.models import CompanyProfile
from apps.catalogs.models import Position
from apps.opportunities.models import Opportunity
from .models import RecommendationFeedback


class FeedbackTests(TestCase):
    def test_feedback(self):
        student = StudentProfile.objects.create(user=get_user_model().objects.create_user(email='feedback@example.com', role='STUDENT'), full_name='Student')
        user = get_user_model().objects.create_user(email='feedback-company@example.com', role='EMPLOYER')
        company = CompanyProfile.objects.create(user=user, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email=user.email)
        opp = Opportunity.objects.create(company=company, position=Position.objects.create(name='Dev', field='IT'), title='Intern')
        obj = RecommendationFeedback.objects.create(student=student, opportunity=opp, action='INTERESTED')
        with self.assertRaises(IntegrityError), transaction.atomic():
            RecommendationFeedback.objects.create(student=student, opportunity=opp, action='SKIPPED')
        obj.action = 'SKIPPED'
        obj.full_clean()
        obj.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            RecommendationFeedback.objects.filter(pk=obj.pk).update(action='BAD')
        opp.delete()
        self.assertFalse(RecommendationFeedback.objects.filter(pk=obj.pk).exists())
