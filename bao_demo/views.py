"""Session-only preview; no writes to project database."""
from datetime import date, timedelta
from django import forms
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST
from apps.schedules.intervals import union, subtract, minutes

class IntervalForm(forms.Form):
    subject = forms.CharField(max_length=150,label="Tên buổi học / khung giờ")
    kind = forms.ChoiceField(label="Loại lịch",choices=[("STUDY","Lịch học"),("FREE","Rảnh"),("BUSY","Bận")])
    weekday = forms.TypedChoiceField(label="Thứ",choices=[(i, x) for i,x in enumerate(["Thứ hai","Thứ ba","Thứ tư","Thứ năm","Thứ sáu","Thứ bảy","Chủ nhật"])], coerce=int)
    start_time = forms.TimeField(label="Giờ bắt đầu",widget=forms.TimeInput(format="%H:%M",attrs={"type":"time"}))
    end_time = forms.TimeField(label="Giờ kết thúc",widget=forms.TimeInput(format="%H:%M",attrs={"type":"time"}))
    valid_from = forms.DateField(label="Hiệu lực từ",widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}))
    valid_to = forms.DateField(label="Hiệu lực đến",widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}))
    def clean(self):
        d=super().clean()
        if d.get("start_time") and d.get("end_time") and d["start_time"] >= d["end_time"]:
            self.add_error("end_time","Giờ kết thúc phải sau giờ bắt đầu.")
        if d.get("valid_from") and d.get("valid_to") and d["valid_from"] > d["valid_to"]:
            self.add_error("valid_to","Ngày kết thúc không hợp lệ.")
        return d

def context(request, form=None):
    today=date.today()
    try:
        monday=date.fromisoformat(request.GET.get("week",today.isoformat()))
    except ValueError:
        monday=today
    monday-=timedelta(days=monday.weekday())
    rows=request.session.get("bao_intervals",[])
    days=[]; study=free=0
    for i in range(7):
        day=monday+timedelta(days=i)
        active=[(j,r) for j,r in enumerate(rows) if r["weekday"]==i and r["valid_from"]<=day.isoformat()<=r["valid_to"]]
        def spans(kind):
            return [(r["start_time"],r["end_time"]) for _,r in active if r["kind"]==kind]
        study+=minutes(spans("STUDY"))
        free+=minutes(subtract(spans("FREE"),spans("STUDY")+spans("BUSY")))
        events=[]
        for j,r in sorted(active,key=lambda x:x[1]["start_time"]):
            events.append(dict(r,index=j, start_label=f'{r["start_time"]//60:02}:{r["start_time"]%60:02}',end_label=f'{r["end_time"]//60:02}:{r["end_time"]%60:02}'))
        days.append({"date":day,"events":events})
    return {"preference":request.session.get("bao_preference"),"form":form or IntervalForm(initial={"valid_from":today,"valid_to":today+timedelta(days=90)}),"days":days,"study":round(study/60,1),"free":round(free/60,1),"monday":monday,"previous":(monday-timedelta(days=7)).isoformat(),"next":(monday+timedelta(days=7)).isoformat()}

def schedule(request):
    from . import extra_views as extra
    tab=request.GET.get("tab","calendar")
    if tab=="availability": return extra.preference(request)
    if tab=="import": return extra.upload(request)
    if tab=="employer": return redirect("bao_employer")
    if tab=="comparison": return redirect("bao_opportunity")
    return render(request,"bao_demo/schedule.html",context(request))

@require_POST
def save(request):
    form=IntervalForm(request.POST)
    if form.is_valid():
        d=form.cleaned_data.copy()
        for key in ("start_time","end_time"):
            t=d[key]; d[key]=t.hour*60+t.minute
        for key in ("valid_from","valid_to"):
            d[key]=d[key].isoformat()
        rows=request.session.get("bao_intervals",[])
        if d in rows:
            form.add_error(None,"Khoảng lịch đã tồn tại.")
        elif len(rows)>=12:
            form.add_error(None,"Bản xem trước hỗ trợ tối đa 12 khoảng lịch.")
        else:
            request.session["bao_intervals"]=rows+[d]
            return redirect("/?tab=availability" if d["kind"]!="STUDY" else "/")
    if request.POST.get("kind") in ("BUSY","FREE"):
        from .extra_views import availability_page
        return availability_page(request, interval_form=form)
    return render(request,"bao_demo/schedule.html",context(request,form),status=400)

@require_POST
def remove(request):
    rows=request.session.get("bao_intervals",[])
    try:
        i=int(request.POST.get("index","-1"))
        if 0<=i<len(rows):
            rows.pop(i)
            request.session["bao_intervals"]=rows
    except ValueError:
        pass
    return redirect("bao_schedule")
