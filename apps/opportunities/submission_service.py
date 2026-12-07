"""Employer submission; no publication or external notification."""
from django.apps import apps
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from apps.opportunities.models import Opportunity, OpportunityStatus

@transaction.atomic
def submit_opportunity_for_review(*, actor, opportunity_id):
    from apps.moderation.opportunity_services import completeness_problems
    if not getattr(actor, 'is_authenticated', False) or not actor.pk:
        raise PermissionDenied('Authentication required.')
    # Lock the same non-null joined rows used by moderation review.
    opp = Opportunity.objects.select_related('company__user').select_for_update().filter(pk=opportunity_id, company__user_id=actor.pk).first()
    if opp is None:
        raise PermissionDenied('Opportunity unavailable or not owned by actor.')
    owner = opp.company.user
    if owner.role != 'EMPLOYER' or not owner.can_login:
        raise PermissionDenied('Active employer required.')
    if opp.status != OpportunityStatus.DRAFT:
        raise ValidationError('Only DRAFT can be submitted.', code='conflict')
    # Fail closed if dependent apps are absent.
    for label, model in [('opportunities','OpportunityRequirement'), ('schedules','WorkSchedule')]:
        apps.get_model(label, model)
    problems = completeness_problems(opp)
    if problems:
        raise ValidationError(problems)
    opp.status = OpportunityStatus.PENDING
    opp.full_clean()
    opp.save(update_fields=['status', 'updated_at'])
    return opp
