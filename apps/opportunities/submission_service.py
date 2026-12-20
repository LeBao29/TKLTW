"""Publish directly after owner, verification and completeness checks."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.accounts.audit import log_event
from .models import Opportunity, OpportunityStatus
from .composer import sync_hours


@transaction.atomic
def publish_opportunity(*, actor, opportunity_id):
    from apps.moderation.opportunity_services import completeness_problems
    if not getattr(actor, "is_authenticated", False) or not actor.pk:
        raise PermissionDenied
    opp = Opportunity.objects.select_related("company__user").select_for_update().filter(pk=opportunity_id,company__user_id=actor.pk).first()
    if not opp or opp.company.user.role != "EMPLOYER" or not opp.company.user.can_login:
        raise PermissionDenied("Chỉ chủ doanh nghiệp đang hoạt động được đăng tin.")
    if opp.status not in (OpportunityStatus.DRAFT, OpportunityStatus.PENDING):
        raise ValidationError("Chỉ được đăng tin nháp hoặc tin chờ đăng cũ.")
    sync_hours(opp, persist=False)
    problems = completeness_problems(opp)
    if problems:
        raise ValidationError(problems)
    previous = opp.status
    opp.status = OpportunityStatus.PUBLISHED
    opp.published_at = opp.published_at or timezone.now()
    opp.full_clean()
    opp.save(update_fields=["status","published_at","hours_per_week","updated_at"])
    log_event("opportunity_published", actor=actor,target=opp,previous_status=previous,new_status=opp.status)
    return opp


# Old callers keep working, but no pre-publication review is initiated.
submit_opportunity_for_review = publish_opportunity
