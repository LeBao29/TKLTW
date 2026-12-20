from django import template
from django.apps import apps

register = template.Library()


@register.simple_tag
def has_intake_chat(user):
    if not apps.is_installed("apps.companies"):
        return False
    from apps.companies.staff_rbac import intake_grants
    return intake_grants(user).exists()
