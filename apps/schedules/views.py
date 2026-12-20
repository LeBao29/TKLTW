from datetime import date,timedelta
from django.contrib import messages
from django.db import IntegrityError,transaction
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_POST,require_http_methods
from django.utils import timezone
from apps.accounts.permissions import role_required
from apps.students.services import get_or_create_student_profile
from apps.opportunities.models import Opportunity
from apps.applications.models import Application, ApplicationStatus
from apps.matching.services import match
from .models import StudentSchedule,Availability,StudentWorkPreference,WorkSchedule
from .comparison import shift_occurs
from .forms import StudyForm,AvailabilityForm,ShiftForm,PreferenceForm
from .intervals import free_intervals, minutes
from .weekly_importers import parse_weekly_upload
from .weekly import WEEKLY_FROM,WEEKLY_TO,normalize_subject,unique_weekly
from apps.students.models import StudentProfile

KINDS={"study":(StudentSchedule,StudyForm),"availability":(Availability,AvailabilityForm)}
def editable_slots(model, student):
    qs = model.objects.filter(student=student)
    return qs.filter(kind=Availability.Kind.BUSY) if model is Availability else qs


def weekly_day(day, studies, busy):
    events = sorted(
        (r for r in studies + busy if r.weekday == day.weekday()),
        key=lambda r: (r.start_time, r.end_time),
    )
    gaps = free_intervals([(r.start_time, r.end_time) for r in events])
    def clock(value):
        return f"{value // 60:02}:{value % 60:02}"
    return dict(
        date=day,
        events=[dict(display(r), busy=isinstance(r, Availability)) for r in events],
        free_slots=[f"{clock(a)}–{clock(b)}" for a, b in gaps],
    )


def display(obj):
    return dict(pk=obj.pk,subject=normalize_subject(obj.subject) if isinstance(obj,StudentSchedule) else (obj.get_kind_display() if isinstance(obj,Availability) else "Ca tiếp nhận"),weekday=["T2","T3","T4","T5","T6","T7","CN"][obj.weekday],start=f"{obj.start_time//60:02}:{obj.start_time%60:02}",end=f"{obj.end_time//60:02}:{obj.end_time%60:02}",first=obj.valid_from,last=obj.valid_to,mandatory=getattr(obj,"mandatory",False))

def save_form(form,owner,field):
    if not form.is_valid(): return False
    obj=form.save(commit=False); setattr(obj,field,owner)
    try:
        with transaction.atomic():
            if isinstance(obj,(StudentSchedule,Availability)):
                StudentProfile.objects.select_for_update().get(pk=owner.pk)
                old=type(obj).objects.filter(student=owner,pk=obj.pk).first() if obj.pk else None
                def same_slot(value):
                    qs=type(obj).objects.filter(student=owner,weekday=value.weekday,start_time=value.start_time,end_time=value.end_time)
                    return qs.filter(kind=value.kind) if isinstance(value,Availability) else qs
                duplicates=same_slot(old).exclude(pk=obj.pk) if old else type(obj).objects.none()
                if same_slot(obj).exclude(pk=obj.pk).exclude(pk__in=duplicates.values("pk")).exists():
                    form.add_error(None,"Khung giờ này đã tồn tại."); return False
                duplicates.delete()
                obj.valid_from=WEEKLY_FROM; obj.valid_to=WEEKLY_TO
            obj.save()
    except IntegrityError:
        form.add_error(None,"Khung giờ trùng hoặc dữ liệu không hợp lệ."); return False
    return True

@role_required("STUDENT")
@require_http_methods(["GET","POST"])
def schedule(request):
    student=get_or_create_student_profile(request.user)
    tab=request.GET.get("tab","study")
    if tab not in ("study","availability","import"): tab="study"
    forms={"study":StudyForm(),"availability":AvailabilityForm(),"preference":PreferenceForm(instance=StudentWorkPreference.objects.filter(student=student).first())}
    preview=None; errors=[]
    if request.method=="POST":
        action=request.POST.get("action")
        if action in KINDS:
            model,cls=KINDS[action]
            obj=get_object_or_404(editable_slots(model, student),pk=request.POST["pk"]) if request.POST.get("pk") else None
            forms[action]=cls(request.POST,instance=obj)
            if save_form(forms[action],student,"student"): return redirect("/student/schedule/?tab="+action)
            tab=action
        elif action=="clear_preference":
            StudentWorkPreference.objects.filter(student=student).delete()
            messages.success(request,"Đã bỏ mục tiêu thời gian đã lưu. Điểm lịch vẫn dùng toàn bộ giờ trống trong thời khóa biểu.")
            return redirect("/student/schedule/?tab=availability")
        elif action=="preference":
            forms["preference"]=PreferenceForm(request.POST,instance=StudentWorkPreference.objects.filter(student=student).first())
            if save_form(forms["preference"],student,"student"): return redirect("/student/schedule/?tab=availability")
            tab="availability"
        elif action=="preview":
            tab="import"; request.session.pop("schedule_import",None)
            try:
                preview,errors=parse_weekly_upload(request.FILES["file"])
                if not errors and preview: request.session["schedule_import"]={"student":student.pk,"rows":preview}
            except Exception:
                errors=["Không đọc được file. Kiểm tra định dạng Excel/ICS và nội dung."]
        elif action in ("confirm","confirm_replace"):
            pending=request.session.pop("schedule_import",None)
            if pending and pending["student"]==student.pk:
                with transaction.atomic():
                    StudentProfile.objects.select_for_update().get(pk=student.pk)
                    if action=="confirm_replace":
                        StudentSchedule.objects.filter(student=student).delete()
                    for row in pending["rows"]:
                        key={k:row[k] for k in ("weekday","start_time","end_time")}
                        existing=StudentSchedule.objects.filter(student=student,**key)
                        if not existing.exists():
                            StudentSchedule.objects.create(student=student,**key,subject=row["subject"],valid_from=WEEKLY_FROM,valid_to=WEEKLY_TO)
                messages.success(request,"Đã cập nhật thời khóa biểu.")
            return redirect("/student/schedule/")
    elif request.GET.get("edit") and tab in KINDS:
        model,cls=KINDS[tab]
        forms[tab]=cls(instance=get_object_or_404(editable_slots(model, student),pk=request.GET["edit"]))
    studies=list(unique_weekly(StudentSchedule.objects.filter(student=student).order_by("weekday","start_time","-updated_at","-pk")))
    availability=list(unique_weekly(editable_slots(Availability, student).order_by("weekday","start_time","-updated_at","-pk")))
    try: week=date.fromisoformat(request.GET.get("week",""))
    except ValueError: week=timezone.localdate()
    week-=timedelta(days=week.weekday())
    days=[]
    for i in range(7):
        day=week+timedelta(days=i)
        days.append(weekly_day(day, studies, availability))
    return render(request,"schedules/student.html",dict(tab=tab,forms=forms,studies=[display(r) for r in studies],availability=[display(r) for r in availability],days=days,previous=week-timedelta(days=7),following=week+timedelta(days=7),preview=preview,errors=errors,can_confirm=bool(preview and not errors)))

@role_required("STUDENT")
@require_POST
def remove(request,kind,pk):
    student=get_or_create_student_profile(request.user)
    if kind not in KINDS: from django.http import Http404; raise Http404
    with transaction.atomic():
        StudentProfile.objects.select_for_update().get(pk=student.pk)
        obj=get_object_or_404(editable_slots(KINDS[kind][0], student),pk=pk)
        qs=type(obj).objects.filter(student=student,weekday=obj.weekday,start_time=obj.start_time,end_time=obj.end_time)
        if isinstance(obj,Availability): qs=qs.filter(kind=obj.kind)
        qs.delete()
    return redirect("/student/schedule/?tab="+kind)

@role_required("EMPLOYER")
@require_http_methods(["GET","POST"])
@transaction.atomic
def employer(request):
    jobs=Opportunity.objects.filter(company__user=request.user).order_by("title","pk")
    job_id=request.GET.get("job") or request.POST.get("job")
    job=get_object_or_404(jobs,pk=job_id) if job_id else jobs.first()
    form=ShiftForm(job=job)
    if job and request.method=="POST":
        job=Opportunity.objects.select_for_update().get(pk=job.pk,company__user=request.user)
        if job.status != "DRAFT":
            messages.error(request,"Chỉ được sửa lịch tiếp nhận của tin nháp.")
            return redirect("/employer/schedule/?job="+str(job.pk))
        if request.POST.get("action")=="delete":
            get_object_or_404(WorkSchedule,opportunity=job,pk=request.POST.get("pk")).delete()
            from apps.opportunities.composer import sync_hours
            sync_hours(job)
            return redirect("/employer/schedule/?job="+str(job.pk))
        obj=get_object_or_404(WorkSchedule,opportunity=job,pk=request.POST["pk"]) if request.POST.get("pk") else None
        form=ShiftForm(request.POST,instance=obj,job=job)
        if save_form(form,job,"opportunity"):
            from apps.opportunities.composer import sync_hours
            sync_hours(job)
            return redirect("/employer/schedule/?job="+str(job.pk))
    elif job and request.GET.get("edit"):
        form=ShiftForm(job=job,instance=get_object_or_404(WorkSchedule,opportunity=job,pk=request.GET["edit"]))
    candidates=[dict(application=a,result=match(a.student,job)) for a in Application.objects.filter(opportunity=job).exclude(status=ApplicationStatus.WITHDRAWN).select_related("student")] if job else []
    shifts = []
    weekly_minutes = 0
    if job:
        slots_by_day = {day: [] for day in range(7)}
        for row in WorkSchedule.objects.filter(opportunity=job).order_by("weekday", "start_time"):
            active = shift_occurs(row.weekday, job.start_date, job.end_date)
            shifts.append(dict(display(row), active=active))
            slots_by_day[row.weekday].append((row.start_time, row.end_time))
        weekly_minutes = sum(minutes(slots) for slots in slots_by_day.values())
    return render(request,"schedules/employer.html",dict(jobs=jobs,job=job,form=form,shifts=shifts,candidates=candidates,weekly_hours=round(weekly_minutes/60,2),weekly_shortage=bool(job and job.hours_per_week and weekly_minutes < round(job.hours_per_week * 60))))
