from django import forms
from .comparison import shift_occurs
from .weekly import normalize_subject
from .models import StudentSchedule,Availability,StudentWorkPreference,WorkSchedule

class IntervalForm(forms.ModelForm):
    start_time=forms.TimeField(label="Bắt đầu",widget=forms.TimeInput(attrs={"type":"time"},format="%H:%M"))
    end_time=forms.TimeField(label="Kết thúc",widget=forms.TimeInput(attrs={"type":"time"},format="%H:%M"))
    weekday=forms.TypedChoiceField(label="Ngày",choices=list(enumerate(["Thứ Hai","Thứ Ba","Thứ Tư","Thứ Năm","Thứ Sáu","Thứ Bảy","Chủ nhật"])),coerce=int)
    valid_from=forms.DateField(label="Từ ngày",widget=forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"))
    valid_to=forms.DateField(label="Đến ngày",widget=forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"))
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        if self.instance.pk:
            for key in ("start_time","end_time"):
                v=getattr(self.instance,key)
                self.initial[key]=f"{v//60:02}:{v%60:02}"
    def clean_start_time(self):
        t=self.cleaned_data["start_time"]; return t.hour*60+t.minute
    def clean_end_time(self):
        t=self.cleaned_data["end_time"]; return t.hour*60+t.minute
    def clean(self):
        d=super().clean()
        if d.get("start_time") is not None and d.get("end_time") is not None and d["start_time"]>=d["end_time"]: self.add_error("end_time","Giờ kết thúc phải sau giờ bắt đầu.")
        if d.get("valid_from") and d.get("valid_to") and d["valid_from"]>d["valid_to"]: self.add_error("valid_to","Ngày kết thúc không hợp lệ.")
        return d

class WeeklyIntervalForm(IntervalForm):
    valid_from=None
    valid_to=None

class StudyForm(WeeklyIntervalForm):
    def clean_subject(self):
        return normalize_subject(self.cleaned_data["subject"])
    class Meta:
        model=StudentSchedule
        fields=("subject","weekday","start_time","end_time")
        labels={"subject":"Môn học"}
class AvailabilityForm(WeeklyIntervalForm):
    class Meta:
        model=Availability
        fields=("weekday","start_time","end_time")

    def clean(self):
        data = super().clean()
        if self.data.get("kind") not in (None, "BUSY"):
            raise forms.ValidationError("Giờ rảnh được tính tự động. Chỉ cần nhập giờ bận.")
        self.instance.kind = Availability.Kind.BUSY
        return data

class ShiftForm(IntervalForm):
    def __init__(self, *args, job=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.job = job
        if job and not self.instance.pk:
            self.initial.setdefault("valid_from", job.start_date)
            self.initial.setdefault("valid_to", job.end_date)

    def clean(self):
        data = super().clean()
        if all(k in data for k in ("weekday", "valid_from", "valid_to")):
            if not shift_occurs(data["weekday"], data["valid_from"], data["valid_to"],
                                getattr(self.job, "start_date", None), getattr(self.job, "end_date", None)):
                self.add_error("valid_to", "Thứ đã chọn phải xuất hiện ít nhất một lần trong khoảng áp dụng ca và kỳ học việc.")
        return data

    class Meta:
        model=WorkSchedule
        fields=("weekday","start_time","end_time","valid_from","valid_to","mandatory")
        labels={"mandatory":"Ca bắt buộc"}
class PreferenceForm(forms.ModelForm):
    class Meta:
        model=StudentWorkPreference
        fields=("max_hours_per_week","available_from","available_to")
        labels={"max_hours_per_week":"Số giờ tối đa / tuần","available_from":"Có thể học việc từ","available_to":"Đến ngày"}
        widgets={k:forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d") for k in ("available_from","available_to")}
    def clean(self):
        d=super().clean()
        if d.get("available_from") and d.get("available_to") and d["available_from"]>d["available_to"]: self.add_error("available_to","Khoảng ngày không hợp lệ.")
        return d
