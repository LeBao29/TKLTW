from django import forms
from django.core.exceptions import ValidationError

from .models import Major, Position, School, Skill


class SchoolForm(forms.ModelForm):
    class Meta:
        model = School
        fields = ["name", "address"]

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise ValidationError("Vui lòng nhập tên trường.")
        qs = School.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Trường học này đã tồn tại trong danh mục.")
        return name


class MajorForm(forms.ModelForm):
    class Meta:
        model = Major
        fields = ["school", "name"]

    def clean(self):
        cleaned = super().clean()
        school = cleaned.get("school")
        name = (cleaned.get("name") or "").strip()
        if name:
            cleaned["name"] = name
        if school and name:
            qs = Major.objects.filter(school=school, name__iexact=name)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("name", "Ngành học này đã tồn tại trong trường đã chọn.")
        return cleaned


class PositionForm(forms.ModelForm):
    class Meta:
        model = Position
        fields = ["field", "name"]

    def clean(self):
        cleaned = super().clean()
        field = (cleaned.get("field") or "").strip()
        name = (cleaned.get("name") or "").strip()
        if field:
            cleaned["field"] = field
        if name:
            cleaned["name"] = name
        if field and name:
            qs = Position.objects.filter(field__iexact=field, name__iexact=name)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("name", "Vị trí này đã tồn tại trong lĩnh vực đã chọn.")
        return cleaned


class SkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ["category", "name"]

    def clean(self):
        cleaned = super().clean()
        category = (cleaned.get("category") or "").strip()
        name = (cleaned.get("name") or "").strip()
        if category:
            cleaned["category"] = category
        if name:
            cleaned["name"] = name
        if category and name:
            qs = Skill.objects.filter(category__iexact=category, name__iexact=name)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("name", "Kỹ năng này đã tồn tại trong nhóm đã chọn.")
        return cleaned
