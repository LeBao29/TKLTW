
from django import forms

from .models import InterviewMode, InterviewStatus


class InterviewScheduleForm(forms.Form):

    starts_at = forms.DateTimeField(
        label="Thời gian bắt đầu",
        widget=forms.DateTimeInput(
            attrs={
                "type": "datetime-local",
                "class": "form-control",
            },
            format="%Y-%m-%dT%H:%M",
        ),
    )

    ends_at = forms.DateTimeField(
        label="Thời gian kết thúc",
        widget=forms.DateTimeInput(
            attrs={
                "type": "datetime-local",
                "class": "form-control",
            },
            format="%Y-%m-%dT%H:%M",
        ),
    )

    mode = forms.ChoiceField(
        label="Hình thức phỏng vấn",
        choices=InterviewMode.choices,
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    location_or_link = forms.CharField(
        label="Địa điểm hoặc đường dẫn",
        max_length=500,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Địa chỉ hoặc link cuộc họp",
            }
        ),
    )

    def clean(self):
        cleaned_data = super().clean()

        starts_at = cleaned_data.get("starts_at")
        ends_at = cleaned_data.get("ends_at")

        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error(
                "ends_at",
                "Thời gian kết thúc phải sau thời gian bắt đầu.",
            )

        return cleaned_data


class InterviewStatusForm(forms.Form):

    new_status = forms.ChoiceField(
        choices=InterviewStatus.choices,
    )
