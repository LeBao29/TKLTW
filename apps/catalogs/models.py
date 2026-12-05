"""Danh mục dùng chung: Trường/Ngành (MD090), Vị trí/Lĩnh vực (MD088), Kỹ năng (MD089)."""
from django.db import models

from core.models import BaseModel


class School(BaseModel):
    name = models.CharField("Tên trường", max_length=150, unique=True)
    address = models.CharField("Địa chỉ", max_length=255, blank=True, default="")

    class Meta:
        ordering = ["name"]
        verbose_name = "Trường học"
        verbose_name_plural = "Danh mục trường học"

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.address = (self.address or "").strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class Major(BaseModel):
    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="majors",
        verbose_name="Trường học",
    )
    name = models.CharField("Tên ngành", max_length=150)

    class Meta:
        ordering = ["school__name", "name"]
        verbose_name = "Ngành học"
        verbose_name_plural = "Danh mục ngành học"
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="uq_catalogs_major_school_name",
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} — {self.school.name}"


class Position(BaseModel):
    name = models.CharField("Tên vị trí", max_length=150)
    field = models.CharField("Lĩnh vực", max_length=150)

    class Meta:
        ordering = ["field", "name"]
        verbose_name = "Vị trí học việc"
        verbose_name_plural = "Danh mục lĩnh vực và vị trí"
        constraints = [
            models.UniqueConstraint(
                fields=["field", "name"],
                name="uq_catalogs_position_field_name",
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.field = self.field.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} ({self.field})"


class Skill(BaseModel):
    name = models.CharField("Tên kỹ năng", max_length=150)
    category = models.CharField("Nhóm kỹ năng", max_length=150)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = "Kỹ năng"
        verbose_name_plural = "Danh mục kỹ năng"
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"],
                name="uq_catalogs_skill_category_name",
            )
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.category = self.category.strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} ({self.category})"
