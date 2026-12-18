from django import forms
from django.utils import timezone
from .models import Opportunity, OpportunityRequirement

class OpportunityForm(forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = ("title", "position", "description", "location", "mode", "slots",
                  "start_date", "end_date", "hours_per_week", "deadline", "benefits", "conditions", "allowance")
        labels = dict(title="Tiêu đề", position="Vị trí học việc", description="Mô tả công việc",
                      location="Địa điểm", mode="Hình thức", slots="Số lượng tuyển",
                      start_date="Ngày bắt đầu", end_date="Ngày kết thúc", hours_per_week="Số giờ / tuần",
                      deadline="Hạn ứng tuyển", benefits="Quyền lợi", conditions="Điều kiện", allowance="Trợ cấp (VNĐ)")
        widgets = {k: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}) for k in ("start_date", "end_date", "deadline")}

    def clean(self):
        data = super().clean()
        start, end, deadline = (data.get(k) for k in ("start_date", "end_date", "deadline"))
        if start and end and end < start:
            self.add_error("end_date", "Ngày kết thúc phải từ ngày bắt đầu trở đi.")
        if deadline and end and deadline > end:
            self.add_error("deadline", "Hạn ứng tuyển không được sau ngày kết thúc.")
        return data

class RenewalForm(forms.Form):
    deadline = forms.DateField(label="Hạn ứng tuyển mới", widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(label="Ngày kết thúc học việc mới", widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, job, **kwargs):
        super().__init__(*args, **kwargs)
        self.job = job
        self.initial.setdefault("end_date", job.end_date)

    def clean(self):
        data = super().clean()
        deadline, end = data.get("deadline"), data.get("end_date")
        if deadline and (deadline < timezone.localdate() or (self.job.deadline and deadline <= self.job.deadline)):
            self.add_error("deadline", "Hạn mới phải còn hiệu lực và sau hạn cũ.")
        if end and self.job.end_date and end < self.job.end_date:
            self.add_error("end_date", "Không được rút ngắn kỳ học việc khi gia hạn.")
        if deadline and end and deadline > end:
            self.add_error("deadline", "Hạn ứng tuyển phải trước hoặc bằng ngày kết thúc học việc.")
        return data


class RequirementForm(forms.ModelForm):
    class Meta:
        model = OpportunityRequirement
        fields = ("skill", "min_level", "required")
        labels = {"skill": "Kỹ năng", "min_level": "Mức tối thiểu (1–5)", "required": "Bắt buộc"}
