from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from apps.catalogs.models import Position, Skill
from apps.companies.models import CompanyProfile
from .models import Opportunity, OpportunityRequirement


class OpportunityTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(email='opp@example.com', role='EMPLOYER')
        self.company = CompanyProfile.objects.create(user=user, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email='opp@example.com')
        self.position = Position.objects.create(name='Developer', field='IT')
        self.opp = Opportunity.objects.create(company=self.company, position=self.position, title='Intern')

    def test_draft_allowed(self):
        self.opp.full_clean()
        self.assertEqual(self.opp.status, 'DRAFT')

    def test_incomplete_pending_rejected(self):
        self.opp.status = 'PENDING'
        with self.assertRaises(ValidationError):
            self.opp.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.opp.save()

    def test_complete_pending(self):
        self.opp.status = 'PENDING'
        self.opp.description = 'Description'
        self.opp.location = 'Da Nang'
        self.opp.mode = 'ONSITE'
        self.opp.slots = 2
        self.opp.hours_per_week = 20
        self.opp.deadline = date(2030,1,1)
        self.opp.full_clean()
        self.opp.save()

    def test_domains(self):
        for values in ({'slots':0},{'hours_per_week':169},{'allowance':-1},{'mode':'BAD'},{'status':'BAD'},{'start_date':date(2030,2,1),'end_date':date(2030,1,1)}):
            with self.subTest(values=values):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Opportunity.objects.filter(pk=self.opp.pk).update(**values)

    def test_requirement(self):
        skill = Skill.objects.create(name='Python', category='IT')
        OpportunityRequirement.objects.create(opportunity=self.opp, skill=skill, min_level=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            OpportunityRequirement.objects.create(opportunity=self.opp, skill=skill, min_level=3)
        with self.assertRaises(IntegrityError), transaction.atomic():
            OpportunityRequirement.objects.filter(opportunity=self.opp).update(min_level=6)
        with self.assertRaises(ProtectedError):
            skill.delete()

    def test_protect_company_position(self):
        for obj in (self.company, self.position):
            with self.assertRaises(ProtectedError):
                obj.delete()
