"""Django admin helpers for models with private stored files."""
from pathlib import PurePosixPath

from django import forms
from django.contrib import admin
from django.db import models


class PrivateAdminFileInput(forms.ClearableFileInput):
    """Keep normal upload and clear semantics without accessing storage.url()."""

    template_name = "students/widgets/private_admin_file.html"

    def is_initial(self, value):
        return bool(value and getattr(value, "name", None))

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if self.is_initial(value):
            context["widget"]["filename"] = PurePosixPath(value.name).name
        return context


class PrivateFileModelAdmin(admin.ModelAdmin):
    """Render private files; downloads remain in authorized profile views."""

    formfield_overrides = {
        models.FileField: {"widget": PrivateAdminFileInput},
        models.ImageField: {"widget": PrivateAdminFileInput},
    }
