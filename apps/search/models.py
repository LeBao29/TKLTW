from django.db import models
from core.models import BaseModel


class Favorite(BaseModel):
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE)
    opportunity = models.ForeignKey('opportunities.Opportunity', on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['student','opportunity'], name='favorite_student_opp_uq')]
