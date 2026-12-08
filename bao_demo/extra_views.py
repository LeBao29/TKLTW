from datetime import date
from django import forms
from django.shortcuts import render,redirect
from django.views.decorators.http import require_POST
from .views import IntervalForm, context
from apps.schedules.importers import parse_upload
from apps.schedules.comparison import compare

class PreferenceForm(forms.Form):
    max_hours_per_week=forms.IntegerField(min_value=1,max_value=168,label="Số giờ học việc / tuần")
    available_from=forms.DateField(widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}),label="Ngày bắt đầu")
    available_to=forms.DateField(widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}),label="Ngày kết thúc")
    def clean(self):
        d=super().clean()
        if d.get("available_from") and d.get("available_to") and d["available_from"]>d["available_to"]: self.add_error("available_to","Ngày kết thúc không hợp lệ")
        return d
class ShiftForm(IntervalForm):
    mandatory=forms.BooleanField(required=False,label="Ca bắt buộc",initial=True)
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        self.fields["kind"].choices=[("WORK","Tiếp nhận học viên")]
class UploadForm(forms.Form):
    file=forms.FileField(label="Chọn file thời khóa biểu",widget=forms.ClearableFileInput(attrs={"accept":".xlsx,.ics","data-auto-upload":"true"}))
def serialize(d):
    return {k:(v.isoformat() if isinstance(v,date) else v.hour*60+v.minute if k in ("start_time","end_time") else v) for k,v in d.items()}
def page(request,title,form=None,**kw):
    return render(request,"bao_demo/extra.html",dict(title=title,form=form,**kw))

def availability_page(request, preference_form=None, interval_form=None):
    from datetime import timedelta
    today=date.today()
    f=interval_form if interval_form is not None else IntervalForm(initial={"kind":"FREE","valid_from":today,"valid_to":today+timedelta(days=90)})
    f.fields["kind"].choices=[("FREE","Rảnh"),("BUSY","Bận")]
    rows=[dict(r,index=i) for i,r in enumerate(request.session.get("bao_intervals",[])) if r["kind"] in ("FREE","BUSY")]
    return page(request,"Quản lý thời gian bận/rảnh",preference_form if preference_form is not None else PreferenceForm(initial=request.session.get("bao_preference") or {}),tab="availability",availability=rows,interval_form=f)

def preference(request):
    f=PreferenceForm(request.POST or None,initial=request.session.get("bao_preference"))
    if request.method=="POST" and f.is_valid():
        request.session["bao_preference"]=serialize(f.cleaned_data); return redirect("/?tab=availability")
    return availability_page(request,preference_form=f)
def edit(request,index):
    rows=request.session.get("bao_intervals",[])
    if not 0<=index<len(rows): return redirect("bao_schedule")
    initial=rows[index].copy()
    for k in ("start_time","end_time"): initial[k]=f'{initial[k]//60:02}:{initial[k]%60:02}'
    f=IntervalForm(request.POST or None,initial=initial)
    if request.method=="POST" and f.is_valid():
        d=serialize(f.cleaned_data)
        if any(i!=index and r==d for i,r in enumerate(rows)): f.add_error(None,"Lịch đã tồn tại")
        else:
            rows[index]=d;request.session["bao_intervals"]=rows;return redirect("bao_schedule")
    return page(request,"Sửa khoảng lịch",f,tab="calendar",form_action=f"/edit/{index}/")
def shifts(request):
    rows=request.session.get("bao_shifts",[])
    f=ShiftForm(request.POST or None,initial={"kind":"WORK"})
    if request.method=="POST" and f.is_valid():
        d=serialize(f.cleaned_data)
        if d in rows: f.add_error(None,"Ca đã tồn tại")
        elif len(rows)>=6: f.add_error(None,"Bản demo tối đa 6 ca")
        else:
            request.session["bao_shifts"]=rows+[d];return redirect("/?tab=employer")
    return page(request,"Lịch tiếp nhận doanh nghiệp",f,shifts=rows,tab="employer",form_action="/shifts/")
@require_POST
def remove_shift(request,index):
    rows=request.session.get("bao_shifts",[])
    if 0<=index<len(rows): rows.pop(index);request.session["bao_shifts"]=rows
    return redirect("bao_shifts")
def upload(request):
    f=UploadForm(request.POST or None,request.FILES or None)
    if request.method=="POST":
        request.session.pop("bao_pending",None)
        if f.is_valid():
            try:
                rows,errors=parse_upload(f.cleaned_data["file"])
                existing=request.session.get("bao_intervals",[])
                rows=[r for r in rows if r not in existing]
                if not rows and not errors: errors.append("Không có buổi học mới trong file.")
                if len(existing)+len(rows)>12: errors.append("Bản demo chỉ lưu tối đa 12 khoảng lịch")
                if rows and not errors: request.session["bao_pending"]=rows
                return page(request,"Xác nhận import",preview=rows,errors=errors,can_confirm=bool(rows and not errors),tab="import")
            except Exception as e: f.add_error("file","Không đọc được file: "+str(e)[:200])
    return page(request,"Import thời khóa biểu",f,upload=True,tab="import",form_action="/import/")
@require_POST
def confirm(request):
    pending=request.session.pop("bao_pending",[])
    rows=request.session.get("bao_intervals",[])
    new=[r for r in pending if r not in rows]
    if len(rows)+len(new)<=12 and pending:
        request.session["bao_intervals"]=rows+new
        first=min(r["valid_from"] for r in pending)
        return redirect("/?week="+first)
    return redirect("/?tab=import")
class CompareForm(forms.Form):
    first=forms.DateField(widget=forms.DateInput(attrs={"type":"date"}),label="Từ ngày")
    last=forms.DateField(widget=forms.DateInput(attrs={"type":"date"}),label="Đến ngày")
def comparison(request):
    f=CompareForm(request.POST or None)
    result=None
    if request.method=="POST" and f.is_valid():
        try: result=compare(request.session.get("bao_intervals",[]),request.session.get("bao_shifts",[]),request.session.get("bao_preference"),f.cleaned_data["first"],f.cleaned_data["last"])
        except ValueError as e: f.add_error(None,str(e))
    return page(request,"Đối chiếu lịch và mức độ phù hợp ứng viên",f,result=result,tab="comparison",form_action="/comparison/")
