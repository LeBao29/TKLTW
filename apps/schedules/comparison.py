from datetime import date,timedelta
from .intervals import union,subtract,intersect,minutes

def compare(rows,shifts,preference,start,end):
    """Compare each real calendar day, then aggregate per ISO week."""
    if end<start or (end-start).days>366: raise ValueError("Khoảng đối chiếu tối đa 367 ngày")
    if not preference or not shifts or not any(r["kind"]=="FREE" for r in rows):
        return {"status":"INCOMPLETE","weeks":[],"eligible":False,"score":None}
    weeks={}; conflicts=[]; day=start
    while day<=end:
        key=(day-timedelta(days=day.weekday())).isoformat()
        w=weeks.setdefault(key,{"week":key,"required":0,"compatible":0,"mandatory":0,"missing":0})
        def active(r): return r["weekday"]==day.weekday() and r["valid_from"]<=day.isoformat()<=r["valid_to"]
        def spans(items): return [(r["start_time"],r["end_time"]) for r in items]
        blocked=spans([r for r in rows if active(r) and r["kind"] in ("STUDY","BUSY")])
        free=subtract(spans([r for r in rows if active(r) and r["kind"]=="FREE"]),blocked)
        if not preference["available_from"]<=day.isoformat()<=preference["available_to"]: free=[]
        offered=spans([r for r in shifts if active(r)])
        mandatory=spans([r for r in shifts if active(r) and r.get("mandatory",True)])
        fit=intersect(free,offered)
        missing=subtract(mandatory,free)
        w["required"]+=minutes(offered); w["compatible"]+=minutes(fit); w["mandatory"]+=minutes(mandatory); w["missing"]+=minutes(missing)
        for a,b in missing: conflicts.append({"date":day.isoformat(),"start":f"{a//60:02}:{a%60:02}","end":f"{b//60:02}:{b%60:02}"})
        day+=timedelta(days=1)
    for w in weeks.values():
        w["compatible"]=min(w["compatible"],preference["max_hours_per_week"]*60)
        w["missing"]=max(w["missing"],w["mandatory"]-preference["max_hours_per_week"]*60)
    total=sum(w["required"] for w in weeks.values()); fit=sum(w["compatible"] for w in weeks.values())
    eligible=bool(total) and not any(w["missing"] for w in weeks.values())
    return {"status":"READY" if total else "INCOMPLETE","weeks":list(weeks.values()),"eligible":eligible,"score":round(100*fit/total,2) if total else None,"compatible_hours":round(fit/60,2),"conflicts":conflicts}
