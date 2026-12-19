from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from .models import CompanyProfile, CompanyStaffGrant, CompanyStaffRole
from .staff_rbac import company_roles, require_company_role


class StaffRBACTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(email="owner@example.com", role="EMPLOYER", status="ACTIVE")
        self.staff = User.objects.create_user(email="staff@example.com", role="EMPLOYER", status="ACTIVE")
        self.other = User.objects.create_user(email="other@example.com", role="EMPLOYER", status="ACTIVE")
        self.company = CompanyProfile.objects.create(user=self.owner, name="A", tax_code="1", field="IT", address="A", contact_name="A", contact_email="a@example.com")
        self.second = CompanyProfile.objects.create(user=self.other, name="B", tax_code="2", field="IT", address="B", contact_name="B", contact_email="b@example.com")

    def test_owner_and_scoped_grants(self):
        self.assertIn(CompanyStaffRole.OWNER, company_roles(self.owner, self.company))
        grant = CompanyStaffGrant.objects.create(company=self.company, user=self.staff, role=CompanyStaffRole.INTAKE)
        self.assertFalse(company_roles(self.staff, self.company))
        grant.active = True
        grant.save()
        require_company_role(self.staff, self.company, CompanyStaffRole.INTAKE)
        with self.assertRaises(PermissionDenied):
            require_company_role(self.staff, self.second, CompanyStaffRole.INTAKE)
        with self.assertRaises(PermissionDenied):
            require_company_role(self.staff, self.company, CompanyStaffRole.OWNER)
        self.staff.status = "LOCKED"
        self.staff.save()
        self.assertFalse(company_roles(self.staff, self.company))

    def test_owner_grant_cannot_escalate(self):
        CompanyStaffGrant.objects.create(company=self.company, user=self.staff, role=CompanyStaffRole.OWNER, active=True)
        self.assertFalse(company_roles(self.staff, self.company))
