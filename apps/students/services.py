from django.db import transaction
from django.core.exceptions import ValidationError

from .validators import validate_pdf_file
from apps.moderation.notify import notify_review_admins

from .models import Certificate, ReviewStatus, StudentCV, StudentProfile


def get_or_create_student_profile(user) -> StudentProfile:
    profile, _ = StudentProfile.objects.get_or_create(
        user=user,
        defaults={"full_name": user.email.split("@")[0]},
    )
    return profile


@transaction.atomic
def upload_student_cv(student: StudentProfile, title: str, file_obj) -> StudentCV:
    """Tải lên CV mới và đặt làm CV hiện hành (tối đa 1 CV hiện hành/sinh viên)."""
    validate_pdf_file(file_obj)
    student = StudentProfile.objects.select_for_update().get(pk=student.pk)
    StudentCV.objects.filter(student=student, is_current=True).update(is_current=False)
    return StudentCV.objects.create(
        student=student,
        title=title.strip(),
        file=file_obj,
        is_current=True,
    )


@transaction.atomic
def set_current_cv(student: StudentProfile, cv: StudentCV) -> StudentCV:
    student = StudentProfile.objects.select_for_update().get(pk=student.pk)
    if cv.student_id != student.pk:
        raise ValidationError('CV không thuộc sinh viên này.')
    cv = StudentCV.objects.get(pk=cv.pk, student=student)
    StudentCV.objects.filter(student=student, is_current=True).exclude(pk=cv.pk).update(
        is_current=False
    )
    cv.is_current = True
    cv.save(update_fields=["is_current", "updated_at"])
    return cv


@transaction.atomic
def save_certificate(certificate: Certificate, is_update: bool = False) -> Certificate:
    """Khi sinh viên sửa/nộp lại chứng chỉ, đưa trạng thái về PENDING để Admin duyệt lại."""
    if is_update:
        Certificate.objects.select_for_update().get(pk=certificate.pk, student=certificate.student)
        certificate.status = ReviewStatus.PENDING
        certificate.reviewed_by = None
        certificate.reviewed_at = None
        certificate.review_note = ""
    certificate.full_clean()
    certificate.save()
    if certificate.status == ReviewStatus.PENDING:
        notify_review_admins(
            "moderation.verify_certificate",
            "Sinh viên gửi lại chứng chỉ cần xác minh" if is_update else "Có chứng chỉ mới cần xác minh",
            f"Sinh viên {certificate.student.full_name} đã gửi chứng chỉ '{certificate.name}' để xác minh.",
            "moderation:certificate-detail", certificate.pk,
        )
    return certificate
