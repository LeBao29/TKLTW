from django import template
from django.apps import apps

register = template.Library()


@register.simple_tag
def has_intake_chat(user):
    if not apps.is_installed("apps.companies"):
        return False
    from apps.companies.staff_rbac import intake_grants
    return intake_grants(user).exists()



@register.simple_tag
def has_interviewer_calendar(user):
    if not apps.is_installed("apps.companies") or not getattr(user, "is_authenticated", False) or not user.can_login:
        return False
    from apps.companies.staff_rbac import active_grants
    return active_grants("INTERVIEWER").filter(user=user).exists()
