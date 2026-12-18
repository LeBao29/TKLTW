"""Recruitment capacity shared by public visibility and employer actions."""
from django.apps import apps
from django.db.models import Count, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce


def reserved_count_expression(opportunity_field="pk"):
    if not apps.is_installed("apps.applications"):
        return Value(0, output_field=IntegerField())
    from apps.applications.models import Application, RESERVED_STATUSES
    counts = (Application.objects.filter(
        opportunity_id=OuterRef(opportunity_field), status__in=RESERVED_STATUSES
    ).order_by().values("opportunity_id").annotate(total=Count("pk")).values("total"))
    return Coalesce(Subquery(counts, output_field=IntegerField()), Value(0))


def with_reserved_count(queryset):
    return queryset.annotate(reserved_count=reserved_count_expression())


def has_open_slots(opportunity):
    if not opportunity.slots:
        return False
    if not apps.is_installed("apps.applications"):
        return True
    from apps.applications.models import Application, RESERVED_STATUSES
    return Application.objects.filter(
        opportunity_id=opportunity.pk, status__in=RESERVED_STATUSES
    ).count() < opportunity.slots
