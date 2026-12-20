"""Company-scoped authorization primitives. Not a replacement for object checks."""
from django.utils import timezone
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


def active_grants(role):
    return CompanyStaffGrant.objects.filter(
        company__status="VERIFIED", company__user__is_active=True,
        company__user__status="ACTIVE", role=role, active=True,
        user__is_active=True, user__status="ACTIVE", user__role="EMPLOYER",
    ).select_related("user")


def available(company, role):
    return active_grants(role).filter(company=company)


def intake_grants(user):
    grants = active_grants(CompanyStaffRole.INTAKE)
    if not getattr(user, "is_authenticated", False) or not user.can_login or not user.is_employer:
        return grants.none()
    return grants.filter(user=user)


def assigned(user, app, role):
    grants = available(app.opportunity.company, role).filter(user=user)
    if role == "INTAKE":
        return app.status == "SUBMITTED" and grants.exists()
    if role == "INTERVIEWER":
        from apps.interviews.models import Interview
        return app.status == "INTERVIEW" and Interview.objects.filter(
            application=app, interviewer__in=grants, status="CONFIRMED",
            starts_at__lte=timezone.now(),
        ).exists()
    field = {"RECRUITER": "recruiter_id", "MENTOR": "mentor_id"}[role]
    return grants.filter(pk=getattr(app, field)).exists()


def notify_staff(app, role, title, grant_id=None):
    from apps.notifications.services import create_notification
    from django.urls import reverse
    grants = available(app.opportunity.company, role)
    if grant_id is not None:
        grants = grants.filter(pk=grant_id)
    for grant in grants:
        create_notification(recipient=grant.user, title=title,
                            body=f"Đơn #{app.pk} · {app.opportunity.title}",
                            target_url=reverse("companies:staff-home") + f"?company={app.opportunity.company_id}&role={role}#app-{app.pk}")


def staff_application(user, application_id, role):
    from apps.applications.models import Application
    if not getattr(user, "is_authenticated", False) or not user.is_employer or not user.can_login:
        raise PermissionDenied
    app = Application.objects.get(pk=application_id)
    if app.opportunity.company.user_id != user.pk and not assigned(user, app, role):
        raise Application.DoesNotExist
    return app
