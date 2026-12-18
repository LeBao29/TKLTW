"""Shared expiry rules for listings, admin, statistics and applications."""
import logging
from django.core.cache import cache
from django.db import DatabaseError
from django.db.models import Case, CharField, F, Q, Value, When
from django.utils import timezone
from .models import Opportunity, OpportunityStatus as S

logger = logging.getLogger(__name__)
EXPIRABLE = (S.PUBLISHED, S.PAUSED)
RENEWABLE = (*EXPIRABLE, S.EXPIRED)


def expiry_condition(today):
    return Q(status__in=EXPIRABLE) & (Q(deadline__lt=today) | Q(end_date__lt=today))


def effective_status(job, today=None):
    today = today or timezone.localdate()
    if job.status in EXPIRABLE and any(
        value is not None and value < today for value in (job.deadline, job.end_date)
    ):
        return S.EXPIRED
    return job.status


def with_effective_status(queryset, today=None):
    today = today or timezone.localdate()
    return queryset.annotate(current_status=Case(
        When(expiry_condition(today), then=Value(S.EXPIRED)),
        default=F("status"), output_field=CharField(),
    ))


def expire_due_opportunities(today=None):
    """Conditional update preserves applications, moderation history and concurrent renewals."""
    today = today or timezone.localdate()
    return Opportunity.objects.filter(expiry_condition(today)).update(
        status=S.EXPIRED, updated_at=timezone.now()
    )


class OpportunityExpiryMiddleware:
    """Update persisted state on first production traffic each day, including after sleep."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        today = timezone.localdate()
        key = f"opportunities:expiry:v1:{today.isoformat()}"
        if cache.add(key, True, timeout=3600):
            try:
                expire_due_opportunities(today)
            except DatabaseError:
                logger.exception("Opportunity expiry update failed")
                cache.delete(key)
        return self.get_response(request)
