from datetime import timedelta

from django import forms

from apps.accounts.forms import BootstrapFormMixin

from . import periods


class StatsFilterForm(BootstrapFormMixin, forms.Form):
    """Bộ lọc dùng chung cho trang thống kê và xuất báo cáo (xuất đúng theo bộ lọc đang áp dụng)."""

    date_from = forms.DateField(label="Từ ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="Đến ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    granularity = forms.ChoiceField(
        label="Nhóm theo", required=False, choices=[("", "Tự động")] + list(periods.GRANULARITIES)
    )

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        end = cleaned.get("date_to") or periods.today_vn()
        start = cleaned.get("date_from") or (end - timedelta(days=29))
        if start > end:
            raise forms.ValidationError("Khoảng thời gian không hợp lệ: ngày bắt đầu sau ngày kết thúc.")
        if end > periods.today_vn():
            raise forms.ValidationError("Không thể thống kê cho ngày trong tương lai.")
        rng = periods.DateRange(start, end)
        if rng.days > periods.MAX_RANGE_DAYS:
            raise forms.ValidationError(f"Khoảng thời gian tối đa {periods.MAX_RANGE_DAYS} ngày.")
        granularity = cleaned.get("granularity") or periods.auto_granularity(rng)
        if granularity == "day" and rng.days > periods.MAX_DAILY_DAYS:
            raise forms.ValidationError(f"Nhóm theo ngày chỉ dùng cho khoảng tối đa {periods.MAX_DAILY_DAYS} ngày.")
        cleaned.update(range=rng, granularity=granularity)
        return cleaned

    @classmethod
    def default(cls):
        """Bộ lọc mặc định (30 ngày gần nhất) khi chưa có tham số."""
        form = cls({})
        form.is_valid()
        return form
