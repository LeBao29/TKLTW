from django import forms
from django.core.exceptions import ValidationError

from .models import Certificate, Preference, StudentCV, StudentProfile, StudentSkill


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["full_name", "major", "year", "avatar", "bio"]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "Giới thiệu ngắn gọn về định hướng và dự án của bạn..."}),
        }

    def clean_year(self):
        year = self.cleaned_data.get("year")
        if year is not None and (year < 1 or year > 6):
            raise ValidationError("Năm học phải nằm trong khoảng từ 1 đến 6.")
        return year


class StudentCVForm(forms.ModelForm):
    class Meta:
        model = StudentCV
        fields = ["title", "file"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Ví dụ: CV Backend Python 2026"}),
        }


class CertificateForm(forms.ModelForm):
    class Meta:
        model = Certificate
        fields = ["name", "issuer", "issue_date", "serial", "evidence"]
        widgets = {
            "issue_date": forms.DateInput(attrs={"type": "date"}),
        }


class StudentSkillForm(forms.ModelForm):
    class Meta:
        model = StudentSkill
        fields = ["skill", "level", "evidence"]
        widgets = {
            "evidence": forms.TextInput(attrs={"placeholder": "Link GitHub, bài tập lớn hoặc mô tả ngắn..."}),
        }

    def __init__(self, *args, student=None, **kwargs):
        self.student = student
        super().__init__(*args, **kwargs)

    def clean_skill(self):
        skill = self.cleaned_data.get("skill")
        if self.student and skill:
            qs = StudentSkill.objects.filter(student=self.student, skill=skill)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError("Bạn đã khai báo kỹ năng này trong hồ sơ rồi.")
        return skill


class PreferenceForm(forms.ModelForm):
    class Meta:
        model = Preference
        fields = ["position", "mode", "location"]
        widgets = {
            "location": forms.TextInput(attrs={"placeholder": "Ví dụ: Hải Châu, Sơn Trà, Đà Nẵng"}),
        }

    def clean(self):
        cleaned = super().clean()
        position = cleaned.get("position")
        mode = (cleaned.get("mode") or "").strip()
        location = (cleaned.get("location") or "").strip()
        cleaned["location"] = location
        if not position and not mode and not location:
            raise ValidationError("Vui lòng chọn ít nhất một tiêu chí (vị trí, hình thức hoặc địa điểm).")
        return cleaned
