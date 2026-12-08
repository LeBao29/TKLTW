
from django import forms
from django.utils import timezone

from .models import Progress


class ProgressForm(forms.Form):

    report_date = forms.DateField(
        label="Ngày báo cáo",
        initial=timezone.localdate,
        widget=forms.DateInput(
            attrs={
                "type": "date",
                "class": "form-control",
            }
        ),
    )

    content = forms.CharField(
        label="Nội dung nhật ký",
        max_length=5000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Mô tả công việc đã thực hiện...",
            }
        ),
    )

    progress_percent = forms.IntegerField(
        label="Tiến độ hoàn thành (%)",
        min_value=0,
        max_value=100,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": 0,
                "max": 100,
            }
        ),
    )

    def clean_report_date(self):
        report_date = self.cleaned_data["report_date"]

        if report_date > timezone.localdate():
            raise forms.ValidationError(
                "Ngày báo cáo không được nằm trong tương lai."
            )

        return report_date


class EvaluationForm(forms.Form):

    progress = forms.ModelChoiceField(
        label="Nhật ký liên quan",
        queryset=Progress.objects.none(),
        required=False,
        empty_label="Nhận xét chung",
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    comment = forms.CharField(
        label="Nội dung nhận xét",
        max_length=5000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Nhận xét quá trình học việc...",
            }
        ),
    )

    score = forms.DecimalField(
        label="Điểm đánh giá (0–100)",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "min": 0,
                "max": 100,
            }
        ),
    )

    def __init__(self, *args, application, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["progress"].queryset = (
            Progress.objects.filter(
                application=application
            ).order_by("-report_date", "-pk")
        )



class CompletionForm(forms.Form):

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "completion_%s")
        super().__init__(*args, **kwargs)

    comment = forms.CharField(
        label="Đánh giá cuối kỳ",
        max_length=5000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 5,
                "placeholder": "Đánh giá toàn bộ quá trình học việc...",
            }
        ),
    )

    score = forms.DecimalField(
        label="Điểm tổng kết (0–100)",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "min": 0,
                "max": 100,
            }
        ),
    )

    confirm = forms.BooleanField(
        label="Tôi xác nhận sinh viên đã hoàn thành học việc.",
        required=True,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        ),
    )
