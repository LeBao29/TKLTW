"""Single opportunity form: requirements and weekly shift rows are validated together."""
from datetime import timedelta
from decimal import Decimal
from django import forms
from django.forms import BaseFormSet, formset_factory
from apps.catalogs.models import Skill
from apps.schedules.comparison import shift_occurs, weekly_capacity
from apps.schedules.intervals import minutes
from apps.schedules.models import WorkSchedule
from .models import OpportunityRequirement


def hours_from_minutes(value):
    return (Decimal(value) / 60).quantize(Decimal("0.01")) if value else None


def sync_hours(job, *, sync_dates=False, persist=True):
    rows = job.workschedule_set.all()
    if sync_dates and job.start_date and job.end_date:
        rows.update(valid_from=job.start_date, valid_to=job.end_date)
    values = list(rows.values("weekday", "start_time", "end_time"))
    job.hours_per_week = hours_from_minutes(weekly_capacity(values, job.start_date, job.end_date))
    if persist:
        job.save(update_fields=["hours_per_week", "updated_at"])


def duration(shifts, first, last):
    if not first or not last or not 0 <= (last-first).days <= 366:
        return 0, 0
    daily = {i: minutes([(r["start_time"], r["end_time"]) for r in shifts if r["weekday"] == i]) for i in range(7)}
    return weekly_capacity(shifts, first, last), sum(daily[(first+timedelta(days=i)).weekday()] for i in range((last-first).days+1))


class SkillRow(forms.Form):
    skill = forms.ModelChoiceField(queryset=Skill.objects.all().order_by("name"), label="Kỹ năng")
    min_level = forms.IntegerField(min_value=1, max_value=5, initial=1, label="Mức tối thiểu")
    required = forms.BooleanField(required=False, initial=True, label="Bắt buộc")


class ClockPicker(forms.MultiWidget):
    template_name = "opportunities/widgets/clock_picker.html"

    def __init__(self, *, end=False):
        hours = [("", "Giờ"), *((f"{i:02}", f"{i:02}") for i in range(25 if end else 24))]
        mins = [("", "Phút"), *((f"{i:02}", f"{i:02}") for i in range(60))]
        super().__init__([
            forms.Select(choices=hours, attrs={"aria-label": "Giờ"}),
            forms.Select(choices=mins, attrs={"aria-label": "Phút"}),
        ])

    def decompress(self, value):
        if isinstance(value, str) and ":" in value:
            hour, minute = value.split(":", 1)
            return [hour.zfill(2) if hour else "", minute]
        return ["", ""]

    def value_from_datadict(self, data, files, name):
        # Keep older clients that post one HH:MM field working.
        if name + "_0" not in data and name + "_1" not in data:
            return data.get(name, "")
        hour, minute = super().value_from_datadict(data, files, name)
        return f"{hour or ''}:{minute or ''}" if hour or minute else ""

    def id_for_label(self, id_):
        return id_ + "_0" if id_ else ""


class MinuteField(forms.CharField):
    def __init__(self, *args, end=False, **kwargs):
        self.end = end
        super().__init__(*args, max_length=5, widget=ClockPicker(end=end), **kwargs)

    def clean(self, value):
        value = super().clean(value)
        parts = value.split(":")
        if len(parts) != 2 or not all(p.isascii() and p.isdigit() for p in parts) or len(parts[0]) not in (1, 2) or len(parts[1]) != 2:
            raise forms.ValidationError("Nhập giờ dạng HH:MM.")
        h,m = map(int, parts)
        if not (0 <= h < 24 and 0 <= m < 60) and not (self.end and h==24 and m==0):
            raise forms.ValidationError("Giờ không hợp lệ.")
        return h*60+m


class ShiftRow(forms.Form):
    weekday = forms.TypedChoiceField(choices=[("", "Chọn thứ"), *enumerate(("Thứ Hai","Thứ Ba","Thứ Tư","Thứ Năm","Thứ Sáu","Thứ Bảy","Chủ nhật"))], coerce=int, label="Thứ")
    start_time = MinuteField(label="Bắt đầu")
    end_time = MinuteField(end=True, label="Kết thúc")
    mandatory = forms.BooleanField(required=False, initial=True, label="Bắt buộc")

    def clean(self):
        data = super().clean()
        if "start_time" in data and "end_time" in data and data["start_time"] >= data["end_time"]:
            self.add_error("end_time", "Giờ kết thúc phải sau giờ bắt đầu.")
        return data


class UniqueSkills(BaseFormSet):
    def clean(self):
        super().clean()
        seen = set()
        for f in self.forms:
            d = getattr(f, "cleaned_data", {})
            if d and not d.get("DELETE") and "skill" in d:
                if d["skill"].pk in seen:
                    f.add_error("skill", "Kỹ năng bị trùng.")
                seen.add(d["skill"].pk)


class UniqueShifts(BaseFormSet):
    def clean(self):
        super().clean()
        seen = set()
        for f in self.forms:
            d = getattr(f, "cleaned_data", {})
            if d and not d.get("DELETE") and all(k in d for k in ("weekday","start_time","end_time")):
                key = (d["weekday"], d["start_time"], d["end_time"])
                if key in seen:
                    f.add_error("weekday", "Ca bị trùng.")
                seen.add(key)


Skills = formset_factory(SkillRow, formset=UniqueSkills, extra=1, can_delete=True, max_num=100, validate_max=True, absolute_max=150)
Shifts = formset_factory(ShiftRow, formset=UniqueShifts, extra=1, can_delete=True, max_num=100, validate_max=True, absolute_max=150)


def as_time(value):
    return f"{value//60:02}:{value%60:02}"


def composer(job, data=None):
    initial_skills = list(job.opportunityrequirement_set.values("skill","min_level","required")) if job.pk else []
    initial_shifts = [dict(weekday=r.weekday,start_time=as_time(r.start_time),end_time=as_time(r.end_time),mandatory=r.mandatory)
                      for r in job.workschedule_set.order_by("weekday","start_time")] if job.pk else []
    # Legacy API can still save a draft with no nested rows; never erase existing rows in that case.
    bound = data if data is not None and ("skills-TOTAL_FORMS" in data or "shifts-TOTAL_FORMS" in data) else None
    return (Skills(bound, prefix="skills", initial=initial_skills), Shifts(bound, prefix="shifts", initial=initial_shifts))


def rows(formset):
    return [d for d in formset.cleaned_data if d and not d.get("DELETE")]


def validate_rows(form, skills, shifts):
    if not skills.is_bound:
        return True
    a,b = skills.is_valid(), shifts.is_valid()
    if not (a and b):
        return False
    first,last = form.cleaned_data.get("start_date"), form.cleaned_data.get("end_date")
    if rows(shifts):
        if not first or not last or not 0 <= (last-first).days <= 366:
            form.add_error("end_date", "Khai báo kỳ học việc hợp lệ (tối đa 367 ngày) trước khi nhập ca.")
            return False
        for f in shifts.forms:
            d = f.cleaned_data
            if d and not d.get("DELETE") and not shift_occurs(d["weekday"], first, last):
                f.add_error("weekday", "Thứ này không xuất hiện trong kỳ học việc.")
                b = False
    return b


def replace_rows(job, skills, shifts):
    if skills.is_bound:
        job.opportunityrequirement_set.all().delete()
        OpportunityRequirement.objects.bulk_create([OpportunityRequirement(opportunity=job,skill=d["skill"],min_level=d["min_level"],required=d["required"]) for d in rows(skills)])
        job.workschedule_set.all().delete()
        WorkSchedule.objects.bulk_create([WorkSchedule(opportunity=job,weekday=d["weekday"],start_time=d["start_time"],end_time=d["end_time"],mandatory=d["mandatory"],valid_from=job.start_date,valid_to=job.end_date) for d in rows(shifts)])
    sync_hours(job)
