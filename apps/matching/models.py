from django.db import models
from django.db.models import Q, F
from django.core.validators import MinValueValidator, MaxValueValidator
from core.models import BaseModel

class FeedbackAction(models.TextChoices):
    INTERESTED = 'INTERESTED', 'Quan tâm'
    SKIPPED = 'SKIPPED', 'Bỏ qua'


class RecommendationFeedback(BaseModel):
    Action = FeedbackAction
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE)
    opportunity = models.ForeignKey('opportunities.Opportunity', on_delete=models.CASCADE)
    action = models.CharField(max_length=20, choices=FeedbackAction.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['student', 'opportunity'], name='feedback_student_opp_uq'),
            models.CheckConstraint(condition=Q(action__in=FeedbackAction.values), name='feedback_action_ck'),
        ]
