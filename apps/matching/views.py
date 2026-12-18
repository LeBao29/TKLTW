from django.shortcuts import get_object_or_404,redirect
from django.http import HttpResponseBadRequest
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.students.services import get_or_create_student_profile
from .services import public_jobs
from .models import RecommendationFeedback

@role_required("STUDENT")
@require_POST
def feedback(request,pk):
    student=get_or_create_student_profile(request.user)
    opp=get_object_or_404(public_jobs(),pk=pk)
    action=request.POST.get("action")
    if action=="CLEAR": RecommendationFeedback.objects.filter(student=student,opportunity=opp).delete()
    elif action in ("INTERESTED","SKIPPED"): RecommendationFeedback.objects.update_or_create(student=student,opportunity=opp,defaults={"action":action})
    else: return HttpResponseBadRequest("Phản hồi không hợp lệ")
    return redirect("students:dashboard")
