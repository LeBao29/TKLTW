
from django import forms

from apps.students.models import StudentCV

from .models import ApplicationStatus


class ApplicationSubmitForm(forms.Form):
    """MD060: Select CV and submit an application."""

    cv = forms.ModelChoiceField(
        queryset=StudentCV.objects.none(),
        required=False,
        label="Hồ sơ CV",
        empty_label="Không đính kèm CV",
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    cover_note = forms.CharField(
        required=False,
        max_length=3000,
        label="Lời giới thiệu",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": (
                    "Giới thiệu bản thân và lý do "
                    "bạn muốn tham gia học việc..."
                ),
            }
        ),
    )

    def __init__(self, *args, student, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["cv"].queryset = (
            StudentCV.objects.filter(
                student=student
            ).order_by(
                "-is_current",
                "-created_at",
            )
        )

        current_cv = self.fields["cv"].queryset.filter(
            is_current=True
        ).first()

        if current_cv:
            self.fields["cv"].initial = current_cv.pk


class ApplicationStatusForm(forms.Form):
    """MD069-MD070: Update application status."""

    new_status = forms.ChoiceField(
        choices=[],
        label="Trạng thái mới",
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    reason = forms.CharField(
        required=False,
        max_length=1000,
        label="Ghi chú / lý do",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
            }
        ),
    )

    def __init__(
        self,
        *args,
        allowed_statuses=(),
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.fields["new_status"].choices = [
            (value, label)
            for value, label in ApplicationStatus.choices
            if value in allowed_statuses
        ]


class ApplicationWithdrawForm(forms.Form):
    """MD061: Withdraw a submitted application."""

    reason = forms.CharField(
        required=False,
        max_length=1000,
        label="Lý do rút đơn",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Nhập lý do rút đơn nếu có..."
                ),
            }
        ),
    )
