"""Serve only profile image fields, never the private media tree."""
from pathlib import PurePosixPath
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from apps.accounts.models import UserRole
from apps.students.models import StudentProfile
from apps.companies.models import CompanyProfile, ReviewStatus

IMAGE_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}

def _image(field, prefix):
    if not field or not field.name.startswith(prefix):
        raise Http404
    mime = IMAGE_TYPES.get(PurePosixPath(field.name).suffix.lower())
    if not mime:
        raise Http404
    try:
        response = FileResponse(field.open('rb'), content_type=mime)
    except (FileNotFoundError, OSError):
        raise Http404
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response

def student_avatar(request, pk):
    user = request.user
    if not user.is_authenticated or not user.can_login or user.role != UserRole.STUDENT:
        raise Http404
    profile = get_object_or_404(StudentProfile, pk=pk, user=user)
    return _image(profile.avatar, 'students/avatars/')

def company_logo(request, pk):
    company = get_object_or_404(CompanyProfile.objects.select_related('user'), pk=pk)
    user = request.user
    public = company.status == ReviewStatus.VERIFIED and company.user.can_login and company.user.role == UserRole.EMPLOYER
    owner = user.is_authenticated and user.can_login and user.pk == company.user_id and user.role == UserRole.EMPLOYER
    if not (public or owner):
        raise Http404
    return _image(company.logo, 'companies/logos/')
