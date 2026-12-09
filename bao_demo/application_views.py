"""Local single-candidate simulation, not the production application workflow."""
from copy import deepcopy
from uuid import uuid4
from django.shortcuts import render,redirect
from django.views.decorators.http import require_POST
from apps.schedules.application_fit import evaluate_application
from .extra_views import ShiftForm, serialize

def fit(request,shifts):
    return evaluate_application(request.session.get("bao_intervals",[]),shifts,request.session.get("bao_preference"))

def display_shifts(shifts):
    names=("Thứ 2","Thứ 3","Thứ 4","Thứ 5","Thứ 6","Thứ 7","Chủ nhật")
    return [dict(s,day=names[s["weekday"]],start_label=f'{s["start_time"]//60:02}:{s["start_time"]%60:02}',end_label=f'{s["end_time"]//60:02}:{s["end_time"]%60:02}') for s in shifts]

def opportunity(request):
    shifts=request.session.get("bao_shifts",[])
    proposal=request.session.get("bao_proposal")
    return render(request,"bao_demo/application.html",{"mode":"student","shifts":display_shifts(shifts),"application":request.session.get("bao_application"),"proposal":proposal,"proposal_shifts":display_shifts(proposal["shifts"]) if proposal else [],"result":fit(request,shifts),"proposal_result":fit(request,proposal["shifts"]) if proposal else None})

@require_POST
def apply(request):
    if not request.session.get("bao_application"):
        result=fit(request,request.session.get("bao_shifts",[]))
        request.session["bao_application"]={"id":uuid4().hex,"status":"SUBMITTED","initial_score":result["score"]}
    return redirect("bao_opportunity")

def employer(request):
    shifts=request.session.get("bao_shifts",[])
    form=ShiftForm(request.POST if request.method=="POST" else None,initial={"kind":"WORK"})
    if request.method=="POST" and form.is_valid():
        row=serialize(form.cleaned_data)
        if row in shifts: form.add_error(None,"Ca đã tồn tại.")
        elif len(shifts)>=6: form.add_error(None,"Bản demo tối đa 6 ca.")
        else:
            request.session["bao_shifts"]=shifts+[row]
            return redirect("bao_employer")
    return render(request,"bao_demo/application.html",{"mode":"employer","form":form,"shifts":display_shifts(shifts),"application":request.session.get("bao_application"),"proposal":request.session.get("bao_proposal"),"result":fit(request,shifts)})

@require_POST
def send_proposal(request):
    shifts=request.session.get("bao_shifts",[])
    application=request.session.get("bao_application")
    if not shifts or not application:
        return redirect("bao_employer")
    previous=request.session.get("bao_proposal")
    if previous and previous["status"]=="CONFIRMED":
        return redirect("bao_employer")
    request.session["bao_proposal"]={"id":uuid4().hex,"application_id":application["id"],"status":"PENDING","shifts":deepcopy(shifts)}
    return redirect("bao_employer")

@require_POST
def decide(request):
    proposal=request.session.get("bao_proposal")
    application=request.session.get("bao_application")
    if not proposal or not application or proposal["application_id"]!=application["id"] or proposal["id"]!=request.POST.get("proposal_id") or proposal["status"]!="PENDING":
        return redirect("bao_opportunity")
    action=request.POST.get("action")
    if action=="change":
        proposal["status"]="CHANGE_REQUESTED"
    elif action=="confirm":
        result=fit(request,proposal["shifts"])
        if result["status"]!="READY" or not result["eligible"]:
            return redirect("bao_opportunity")
        proposal["status"]="CONFIRMED"
    else:
        return redirect("bao_opportunity")
    request.session["bao_proposal"]=proposal
    return redirect("bao_opportunity")
