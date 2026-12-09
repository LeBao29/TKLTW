"""Standalone fixture adapter for MD052–MD057, no other members' models."""
from datetime import date,timedelta
from django import forms
from django.shortcuts import render,redirect
from django.http import HttpResponseBadRequest
from django.views.decorators.http import require_POST
from apps.matching.engine import calculate_match,recommend_opportunities

SKILLS=("Python","SQL","JavaScript","HTML/CSS","React","Dart")
POSITIONS=(("backend","Backend"),("frontend","Frontend"),("mobile","Mobile"),("data","Data"))
MODES=(("ONSITE","Tại văn phòng"),("REMOTE","Từ xa"),("HYBRID","Hybrid"))
LOCATIONS=(("Hải Châu","Hải Châu"),("Thanh Khê","Thanh Khê"),("Sơn Trà","Sơn Trà"))
class ProfileForm(forms.Form):
    position=forms.ChoiceField(choices=POSITIONS,required=False,label="Vị trí mong muốn")
    mode=forms.ChoiceField(choices=MODES,required=False,label="Hình thức")
    location=forms.ChoiceField(choices=LOCATIONS,required=False,label="Địa điểm")
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for i,name in enumerate(SKILLS):
            self.fields[f"skill_{i}"]=forms.IntegerField(label=name,min_value=0,max_value=5,required=False,help_text="0: chưa có kỹ năng; để trống nếu chưa khai báo")

def demo_jobs(request):
    anchor=request.session.get("bao_matching_anchor")
    if not anchor:
        today=date.today(); anchor=(today-timedelta(days=today.weekday())).isoformat()
        request.session["bao_matching_anchor"]=anchor
    first=date.fromisoformat(anchor); last=first+timedelta(days=6)
    specs=[("Python Backend Intern","backend","ONSITE","Hải Châu",0,480,600,[("Python",4,True),("SQL",4,False)]),("Frontend Intern","frontend","REMOTE","Thanh Khê",2,780,900,[("JavaScript",3,True),("React",3,False)]),("Mobile Intern","mobile","HYBRID","Sơn Trà",4,480,600,[("Dart",4,True)]),("Data Intern","data","ONSITE","Hải Châu",1,480,600,[("Python",3,True),("SQL",3,True)]),("Web Developer Intern","frontend","ONSITE","Hải Châu",3,780,900,[("HTML/CSS",3,True),("JavaScript",3,True)])]
    return [dict(id=i+1,title=title,position=pos,mode=mode,location=loc,company="Doanh nghiệp mẫu "+str(i+1),requirements=req,hours_per_week=2,start_date=first.isoformat(),end_date=last.isoformat(),deadline=last.isoformat(),published_at=first.isoformat(),status="PUBLISHED",shifts=[dict(weekday=day,start_time=a,end_time=b,valid_from=first.isoformat(),valid_to=last.isoformat(),mandatory=True)]) for i,(title,pos,mode,loc,day,a,b,req) in enumerate(specs)]

def inputs(request):
    return (request.session.get("bao_match_profile",{}),request.session.get("bao_intervals",[]),request.session.get("bao_preference"))

def matching(request):
    profile,rows,pref=inputs(request)
    jobs=demo_jobs(request); feedback=request.session.get("bao_match_feedback",{})
    today=date.today()
    initial={f"skill_{i}":profile.get("levels",{}).get(k) for i,k in enumerate(SKILLS)}
    initial.update((profile.get("preferences") or [{}])[0])
    form=ProfileForm(request.POST if request.method=="POST" else None,initial=initial)
    if request.method=="POST" and form.is_valid():
        d=form.cleaned_data
        request.session["bao_match_profile"]={"levels":{k:d[f"skill_{i}"] for i,k in enumerate(SKILLS) if d[f"skill_{i}"] is not None},"preferences":[{k:d[k] for k in ("position","mode","location") if d[k]}]}
        return redirect("bao_matching")
    all_results=[dict(job=j,match=calculate_match(profile,rows,pref,j,today),feedback=feedback.get(str(j["id"]),"")) for j in jobs if j["deadline"]>=today.isoformat()]
    recommended=recommend_opportunities(profile,rows,pref,jobs,feedback,today)
    return render(request,"bao_demo/matching.html",dict(form=form,items=all_results,recommended=[r for r in recommended if r["feedback"]!="INTERESTED"],saved=[r for r in all_results if r["feedback"]=="INTERESTED"],mode="student"))

@require_POST
def feedback(request,job_id):
    action=request.POST.get("action")
    if action not in ("INTERESTED","SKIPPED","CLEAR") or not any(j["id"]==job_id for j in demo_jobs(request)):
        return HttpResponseBadRequest("Phản hồi không hợp lệ")
    values=request.session.get("bao_match_feedback",{})
    if action=="CLEAR": values.pop(str(job_id),None)
    else: values[str(job_id)]=action
    request.session["bao_match_feedback"]=values
    return redirect("bao_matching")

def candidates(request):
    profile,rows,pref=inputs(request)
    jobs=demo_jobs(request)
    try: selected=int(request.GET.get("job",1))
    except ValueError: selected=1
    job=next((j for j in jobs if j["id"]==selected),jobs[0])
    # Same profile and same service as the student view; no invented candidate score.
    item=dict(job=job,match=calculate_match(profile,rows,pref,job,date.today()))
    return render(request,"bao_demo/matching.html",dict(mode="employer",jobs=jobs,selected=job["id"],items=[item]))
