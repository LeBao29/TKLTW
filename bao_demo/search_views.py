"""Two-column search preview, using the same normalized Matching service."""
from datetime import date
from uuid import uuid4
from urllib.parse import urlencode
from django.shortcuts import render,redirect
from django.http import HttpResponseBadRequest,Http404
from django.views.decorators.http import require_POST
from apps.matching.engine import calculate_match
from .matching_views import demo_jobs,inputs,POSITIONS,MODES,LOCATIONS,SKILLS

def current_jobs(request):
    today=date.today().isoformat()
    return [j for j in demo_jobs(request) if j["status"]=="PUBLISHED" and j["deadline"]>=today and j["end_date"]>=today]

def search(request):
    profile,rows,pref=inputs(request)
    filters={k:request.GET.get(k,"").strip()[:150] for k in ("q","location","field","skill","district","mode","schedule")}
    def contains(a,b): return a.casefold() in b.casefold()
    results=[]
    saved=request.session.get("bao_match_feedback",{})
    applied=request.session.get("bao_search_applications",{})
    for job in current_jobs(request):
        skills=[r[0] for r in job["requirements"]]
        if filters["q"] and not contains(filters["q"]," ".join([job["title"],job["company"],*skills])): continue
        if filters["location"] and not contains(filters["location"],job["location"]+" Đà Nẵng"): continue
        if filters["district"] and filters["district"]!=job["location"]: continue
        if filters["field"] and filters["field"]!=job["position"]: continue
        if filters["mode"] and filters["mode"]!=job["mode"]: continue
        if filters["skill"] and not any(contains(filters["skill"],s) for s in skills): continue
        m=calculate_match(profile,rows,pref,job,date.today())
        if filters["schedule"]=="compatible" and not (m["schedule_score"]==100): continue
        results.append(dict(job=job,match=m,skills=skills,saved=saved.get(str(job["id"]))=="INTERESTED",application=applied.get(str(job["id"])),link="?"+urlencode(dict(filters,selected=job["id"]))))
    results.sort(key=lambda x:(x["match"]["total_score"] is None,-(x["match"]["total_score"] or 0),x["job"]["id"]))
    selected=next((x for x in results if str(x["job"]["id"])==request.GET.get("selected")),results[0] if results else None)
    parts=[]
    if selected:
        for label,key in (("Kỹ năng","skill_score"),("Lịch học","schedule_score"),("Nguyện vọng","preference_score")):
            value=selected["match"][key]
            parts.append(dict(label=label,value=value,bar=int(value) if value is not None else 0))
    return render(request,"bao_demo/search.html",dict(items=results,selected=selected,parts=parts,filters=filters,positions=POSITIONS,modes=MODES,locations=LOCATIONS,skills=SKILLS))

def job_for(request,job_id):
    job=next((j for j in current_jobs(request) if j["id"]==job_id),None)
    if job is None: raise Http404("Tin không còn hiệu lực")
    return job

@require_POST
def save(request,job_id):
    job_for(request,job_id)
    values=request.session.get("bao_match_feedback",{})
    key=str(job_id)
    if values.get(key)=="INTERESTED": values.pop(key,None)
    else: values[key]="INTERESTED"
    request.session["bao_match_feedback"]=values
    return redirect("/search/?selected="+key)

@require_POST
def apply(request,job_id):
    job=job_for(request,job_id)
    profile,rows,pref=inputs(request)
    result=calculate_match(profile,rows,pref,job,date.today())
    values=request.session.get("bao_search_applications",{})
    key=str(job_id)
    if key not in values:
        values[key]={"id":uuid4().hex,"status":"SUBMITTED","initial_score":result["total_score"],"schedule_score":result["schedule_score"],"eligible":result["eligible"]}
        request.session["bao_search_applications"]=values
    return redirect("/search/?selected="+key)
