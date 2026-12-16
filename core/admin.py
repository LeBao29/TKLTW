"""Django admin helpers for models with private stored files."""
from pathlib import PurePosixPath

from django import forms
from django.contrib import admin
from django.db import models
from core.file_limits import validate_private_file_size, MAX_PRIVATE_FILE_MIB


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


    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field is not None and isinstance(db_field, models.FileField):
            field.validators.append(validate_private_file_size)
            field.help_text = f"{field.help_text} Tệp tối đa {MAX_PRIVATE_FILE_MIB} MB.".strip()
        return field
