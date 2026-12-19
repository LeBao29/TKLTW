"""Company-scoped authorization primitives. Not a replacement for object checks."""
from django.core.exceptions import PermissionDenied
from .models import CompanyStaffGrant, CompanyStaffRole


def company_roles(user, company):
    if not getattr(user, "is_authenticated", False) or not user.can_login or not user.is_employer:
        return frozenset()
    if company.user_id == user.pk:
        return frozenset(CompanyStaffRole.values)
    return frozenset(CompanyStaffGrant.objects.filter(
        company_id=company.pk, user_id=user.pk, active=True,
    ).exclude(role=CompanyStaffRole.OWNER).values_list("role", flat=True))


def require_company_role(user, company, *roles):
    if not roles or not company_roles(user, company).intersection(roles):
        raise PermissionDenied
