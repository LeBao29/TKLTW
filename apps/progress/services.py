
"""Business services for learning progress and evaluations."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.applications.models import (
    Application,
    ApplicationHistory,
    ApplicationStatus,
)
from apps.applications.services import (
    require_active_user,
    get_accessible_application,
)
from apps.companies.models import CompanyStatus
from apps.opportunities.models import Opportunity
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification

from .models import Progress, Evaluation


S = ApplicationStatus

LEARNING_STATUSES = {
    S.IN_PROGRESS,
    S.COMPLETED,
    S.CANCELLED,
}


# ============================================================
# 1. ACCESS CONTROL
# ============================================================

def get_learning_application(*, user, application_id):
    """Retrieve an owned learning application."""

    if user.is_employer:
        from apps.companies.staff_rbac import staff_application
        application = staff_application(user, application_id, "MENTOR")
    else:
        application = get_accessible_application(user=user, application_id=application_id)

    if application.status not in LEARNING_STATUSES:
        raise PermissionDenied(
            "Đơn chưa bước vào quá trình học việc."
        )

    return application


def _lock_learning_application(*, actor, application_id, role):
    """Lock opportunity and application before writing."""

    require_active_user(actor)

    if actor.role != role:
        raise PermissionDenied(
            "Bạn không có quyền thực hiện thao tác này."
        )

    if role == UserRole.EMPLOYER:
        from apps.companies.staff_rbac import staff_application, assigned
        accessible = staff_application(actor, application_id, "MENTOR")
    else:
        accessible = get_accessible_application(user=actor, application_id=application_id)

    # Keep the same lock order as Application Service.
    Opportunity.objects.select_for_update().get(
        pk=accessible.opportunity_id
    )

    application = Application.objects.select_for_update().get(
        pk=application_id
    )

    if role == UserRole.STUDENT:
        if application.student.user_id != actor.pk:
            raise PermissionDenied(
                "Đơn không thuộc sinh viên này."
            )

    elif role == UserRole.EMPLOYER:
        company = application.opportunity.company

        if company.user_id != actor.pk and not assigned(actor, application, "MENTOR"):
            raise PermissionDenied(
                "Đơn không thuộc doanh nghiệp này."
            )

        if company.status != CompanyStatus.VERIFIED:
            raise PermissionDenied(
                "Doanh nghiệp chưa được xác minh."
            )

    if application.status != S.IN_PROGRESS:
        raise ValidationError(
            "Chỉ được thực hiện khi đang học việc."
        )

    return application


# ============================================================
# 2. READ PROGRESS AND EVALUATIONS
# ============================================================

def get_progress_entries(*, user, application_id):
    """Return progress entries of an owned application."""

    application = get_learning_application(
        user=user,
        application_id=application_id,
    )

    return Progress.objects.filter(
        application=application
    ).order_by("-report_date", "-pk")


def get_evaluations(*, user, application_id):
    """MD067: View employer evaluations."""

    application = get_learning_application(
        user=user,
        application_id=application_id,
    )

    return Evaluation.objects.filter(
        application=application
    ).select_related(
        "reviewer",
        "progress",
    ).order_by("-created_at", "-pk")


# ============================================================
# 3. CREATE PROGRESS
# MD066
# ============================================================

@transaction.atomic
def create_progress(
    *,
    actor,
    application_id,
    content,
    progress_percent,
    report_date=None,
):
    """Create a student learning report."""

    application = _lock_learning_application(
        actor=actor,
        application_id=application_id,
        role=UserRole.STUDENT,
    )

    content = (content or "").strip()

    if len(content) > 5000:
        raise ValidationError(
            "Nội dung nhật ký không vượt quá 5000 ký tự."
        )

    progress = Progress(
        application=application,
        report_date=report_date or timezone.localdate(),
        content=content,
        progress_percent=progress_percent,
    )

    progress.full_clean()
    progress.save()

    create_notification(
        recipient=application.opportunity.company.user,
        notification_type=NotificationType.PROGRESS,
        title="Sinh viên cập nhật tiến độ học việc",
        body=(
            f"Sinh viên {application.student.full_name} "
            f"đã cập nhật tiến độ học việc "
            f"ở mức {progress.progress_percent}%."
        ),
        target_url=reverse(
            "progress:detail",
            kwargs={"application_id": application.pk},
        ),
    )

    if application.mentor_id:
        from apps.companies.staff_rbac import notify_staff
        notify_staff(application, "MENTOR", "Nhật ký học việc mới", application.mentor_id)
    return progress


# ============================================================
# 4. CREATE EVALUATION
# MD073
# ============================================================

@transaction.atomic
def create_evaluation(
    *,
    actor,
    application_id,
    comment,
    score=None,
    progress_id=None,
):
    """Create an employer evaluation."""

    application = _lock_learning_application(
        actor=actor,
        application_id=application_id,
        role=UserRole.EMPLOYER,
    )

    comment = (comment or "").strip()

    if len(comment) > 5000:
        raise ValidationError(
            "Nội dung nhận xét không vượt quá 5000 ký tự."
        )

    progress = None

    if progress_id is not None:
        progress = Progress.objects.filter(
            pk=progress_id,
            application=application,
        ).first()

        if progress is None:
            raise ValidationError(
                "Nhật ký không tồn tại hoặc không thuộc đơn này."
            )

    evaluation = Evaluation(
        application=application,
        progress=progress,
        reviewer=actor,
        comment=comment,
        score=score,
        is_final=False,
    )

    evaluation.full_clean()
    evaluation.save()

    create_notification(
        recipient=application.student.user,
        notification_type=NotificationType.EVALUATION,
        title="Bạn có nhận xét học việc mới",
        body=(
            f"Doanh nghiệp "
            f"{application.opportunity.company.name} "
            f"đã gửi nhận xét về quá trình học việc."
        ),
        target_url=reverse(
            "progress:detail",
            kwargs={"application_id": application.pk},
        ),
    )

    return evaluation


# ============================================================
# 5. COMPLETE LEARNING
# MD074
# ============================================================

@transaction.atomic
def complete_learning(
    *,
    actor,
    application_id,
    comment,
    score=None,
):
    """Create final evaluation and complete learning atomically."""

    application = _lock_learning_application(
        actor=actor,
        application_id=application_id,
        role=UserRole.EMPLOYER,
    )

    comment = (comment or "").strip()

    if len(comment) > 5000:
        raise ValidationError(
            "Nội dung đánh giá không vượt quá 5000 ký tự."
        )

    from .models import LearningTask
    if application.learning_tasks.exclude(status__in=[LearningTask.Status.DONE, LearningTask.Status.CANCELLED]).exists():
        raise ValidationError("Cần hoàn thành hoặc hủy các nhiệm vụ đang mở trước khi kết thúc.")

    if Evaluation.objects.filter(
        application=application,
        is_final=True,
    ).exists():
        raise ValidationError(
            "Đơn đã có đánh giá cuối kỳ."
        )

    evaluation = Evaluation(
        application=application,
        progress=None,
        reviewer=actor,
        comment=comment,
        score=score,
        is_final=True,
    )

    evaluation.full_clean()
    evaluation.save()

    old_status = application.status

    application.status = S.COMPLETED
    application.full_clean()

    application.save(
        update_fields=["status", "updated_at"]
    )

    ApplicationHistory.objects.create(
        application=application,
        from_status=old_status,
        to_status=S.COMPLETED,
        actor=actor,
        reason="Doanh nghiệp xác nhận hoàn thành học việc.",
    )

    create_notification(
        recipient=application.student.user,
        notification_type=NotificationType.EVALUATION,
        title="Bạn đã hoàn thành học việc",
        body=(
            f"Doanh nghiệp "
            f"{application.opportunity.company.name} "
            f"đã xác nhận hoàn thành học việc "
            f"và gửi đánh giá cuối kỳ."
        ),
        target_url=reverse(
            "progress:detail",
            kwargs={"application_id": application.pk},
        ),
    )

    return evaluation
