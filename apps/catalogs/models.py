from django.core.exceptions import ValidationError
from django.db import models
from core.models import BaseModel


class CatalogModel(BaseModel):
    name = models.CharField(max_length=200)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        for field in ('name', 'field', 'category'):
            if hasattr(self, field):
                value = getattr(self, field).strip()
                if not value:
                    raise ValidationError({field: 'Không được để trống.'})
                setattr(self, field, value)

    def __str__(self):
        return self.name


class School(CatalogModel):
    name = models.CharField(max_length=200, unique=True)
    address = models.TextField(blank=True)


class Major(CatalogModel):
    school = models.ForeignKey(School, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['school', 'name'], name='catalogs_major_school_name_uq')]


class Position(CatalogModel):
    field = models.CharField(max_length=120)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['field', 'name'], name='catalogs_position_field_name_uq')]


class Skill(CatalogModel):
    category = models.CharField(max_length=120)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['category', 'name'], name='catalogs_skill_category_name_uq')]
