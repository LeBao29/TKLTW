from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from .models import CompanyProfile, LegalDocument

class CompanyTests(TestCase):
    def setUp(self):
        self.company = CompanyProfile.objects.create(user=get_user_model().objects.create_user(email='company@example.com', role='EMPLOYER'), name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email='contact@example.com')
    def test_legal_protect(self):
        LegalDocument.objects.create(company=self.company, license_no='123', file='legal.pdf')
        with self.assertRaises(ProtectedError):
            self.company.delete()
    def test_status(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            LegalDocument.objects.create(company=self.company, license_no='123', file='legal.pdf', status='INVALID')
