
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


class InterviewStatusForm(forms.Form):

    new_status = forms.ChoiceField(
        choices=InterviewStatus.choices,
    )
