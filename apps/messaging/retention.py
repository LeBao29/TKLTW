"""Seven-day retention for application messages and their attachments."""
import logging
from datetime import timedelta

from django.core.cache import cache
from django.db import DatabaseError
from django.utils import timezone

from .models import Message

logger = logging.getLogger(__name__)
RETENTION = timedelta(days=7)
BATCH_SIZE = 500
CLEANUP_KEY = "messaging:cleanup:v1"


def active_messages(application):
    return Message.objects.filter(application=application, created_at__gt=timezone.now() - RETENTION)


def purge_expired_messages():
    """Bound each cleanup pass and recheck the cutoff at deletion time."""
    cutoff = timezone.now() - RETENTION
    expired = Message.objects.filter(created_at__lte=cutoff)
    ids = list(expired.order_by("created_at", "pk").values_list("pk", flat=True)[:BATCH_SIZE])
    if ids:
        # Message post_delete also removes its private DB attachment in this transaction.
        expired.filter(pk__in=ids).delete()
    return len(ids)


class MessageCleanupMiddleware:
    """Run on production traffic, including the first request after Render wakes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code < 500 and cache.add(CLEANUP_KEY, True, timeout=900):
            try:
                count = purge_expired_messages()
            except DatabaseError:
                logger.exception("Message retention cleanup failed")
                cache.set(CLEANUP_KEY, True, timeout=60)
            else:
                if count == BATCH_SIZE:
                    cache.delete(CLEANUP_KEY)  # Drain any backlog on subsequent requests.
        return response
