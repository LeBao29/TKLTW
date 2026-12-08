"""Matching v1 pure scoring functions; database/eligibility adapter pending."""
def skill_score(levels, requirements):
    if not requirements: return 100.0
    if not levels: return None
    weighted=total=0
    for skill,minimum,required in requirements:
        if not 1<=minimum<=5: raise ValueError("Invalid minimum")
        level=levels.get(skill,0)
        if not 0<=level<=5: raise ValueError("Invalid level")
        weight=2 if required else 1
        weighted+=weight*min(level/minimum,1)
        total+=weight
    return 100*weighted/total

def schedule_score(weeks):
    if not weeks: return None
    if any(a<0 or r<0 for a,r in weeks): raise ValueError("Negative minutes")
    required=sum(r for a,r in weeks)
    return 100*sum(min(a,r) for a,r in weeks)/required if required else None

def preference_score(preferences, opportunity):
    weights={"position":50,"mode":30,"location":20}
    scores=[]
    for p in preferences:
        declared=[k for k in weights if p.get(k) not in (None,"")]
        if declared:
            def normalize(v):
                return " ".join(str(v).casefold().split())
            scores.append(100*sum(weights[k] for k in declared if normalize(p[k])==normalize(opportunity.get(k)))/sum(weights[k] for k in declared))
    return max(scores) if scores else None

def combine(skill,schedule,preference,eligible):
    parts=(skill,schedule,preference)
    if any(x is None for x in parts):
        return {"total_score":None,"status":"INCOMPLETE","eligible":False}
    if any(not 0<=x<=100 for x in parts): raise ValueError("Invalid score")
    score=.5*skill+.3*schedule+.2*preference
    return {"total_score":score,"status":"HIGH" if score>=80 else "MEDIUM" if score>=60 else "LOW","eligible":bool(eligible)}
