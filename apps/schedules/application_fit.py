"""Reusable schedule adapter for applications; no application state or ORM writes."""
from datetime import date
from .comparison import compare

def evaluate_application(rows, shifts, preference, *, hours_per_week=None, start=None, end=None):
    if not shifts:
        return {"status":"INCOMPLETE","weeks":[],"eligible":False,"score":None,"reason":"Doanh nghiệp chưa thiết lập lịch tiếp nhận."}
    first=start or min(date.fromisoformat(s["valid_from"]) for s in shifts)
    last=end or max(date.fromisoformat(s["valid_to"]) for s in shifts)
    try:
        result=compare(rows,shifts,preference,first,last,hours_per_week=hours_per_week)
    except ValueError as exc:
        return {"status":"INCOMPLETE","weeks":[],"eligible":False,"score":None,"reason":str(exc)}
    result.update(first=first.isoformat(),last=last.isoformat())
    if result["status"]=="INCOMPLETE":
        result["reason"]="Cần khai báo giờ rảnh, số giờ học việc và khoảng ngày có thể học việc."
    result["required_hours"]=round(sum(w["required"] for w in result["weeks"])/60,2)
    result["missing_hours"]=round(sum(w["required"]-w["compatible"] for w in result["weeks"])/60,2)
    return result
