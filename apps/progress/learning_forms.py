from django import forms
from django.core.validators import URLValidator
from .models import LearningPlan, LearningTask, WeeklyEvaluation, GuidanceSession


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 3


class PlanForm(StyledModelForm):
    class Meta:
        model = LearningPlan
        fields = ["goals", "milestones", "expected_result"]


class TaskForm(StyledModelForm):
    class Meta:
        model = LearningTask
        fields = ["title", "description", "due_date", "priority"]
        widgets = {"due_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}


class SubmissionForm(forms.Form):
    notes = forms.CharField(label="Nội dung", max_length=5000, required=False, widget=forms.Textarea(attrs={"rows":3, "class":"form-control"}))
    link = forms.URLField(label="Liên kết kết quả", max_length=1000, required=False, validators=[URLValidator(schemes=["http","https"])])
    attachment = forms.FileField(label="Tệp kết quả (tối đa 5 MB)", required=False)

    def clean(self):
        data = super().clean()
        if not data.get("link") and not data.get("attachment"):
            raise forms.ValidationError("Cần nộp tệp hoặc liên kết kết quả.")
        if data.get("attachment"):
            from apps.messaging.attachments import validate_attachment
            data["validated_file"] = validate_attachment(data["attachment"])
        return data


class ReviewForm(forms.Form):
    feedback = forms.CharField(label="Nhận xét", max_length=5000, widget=forms.Textarea(attrs={"rows": 2, "class":"form-control"}))


class WeekForm(StyledModelForm):
    class Meta:
        model = WeeklyEvaluation
        fields = ["week", "attitude", "quality", "skills", "progress", "communication", "comment", "improvement"]


class GuidanceForm(StyledModelForm):
    class Meta:
        model = GuidanceSession
        fields = ["topic", "starts_at", "location"]
        widgets = {"starts_at": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"})}

    def clean_starts_at(self):
        from django.utils import timezone
        value = self.cleaned_data["starts_at"]
        if value <= timezone.now():
            raise forms.ValidationError("Chọn thời gian trong tương lai.")
        return value
