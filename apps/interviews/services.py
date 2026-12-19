
"""Business services for learning interviews."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, BooleanField, Case, When, Value
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserRole, UserStatus
from apps.applications.models import Application, ApplicationStatus
from apps.applications.services import (
    get_accessible_application,
    change_application_status,
)
from apps.companies.models import CompanyStatus
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification
from apps.opportunities.models import Opportunity

from .models import Interview, InterviewMode, InterviewStatus


S = InterviewStatus
A = ApplicationStatus

ACTIVE_INTERVIEW_STATUSES = {
    S.PENDING,
    S.CONFIRMED,
}

SCHEDULABLE_APPLICATION_STATUSES = {
    A.SUBMITTED,
    A.REVIEWING,
    A.INTERVIEW,
}


def with_interview_availability(applications):
    """Expose the same scheduling eligibility in lists and detail pages."""
    active = Interview.objects.filter(
        application_id=OuterRef("pk"), status__in=ACTIVE_INTERVIEW_STATUSES,
    )
    return applications.annotate(has_active_interview=Exists(active)).annotate(
        can_schedule_interview=Case(
            When(
                Q(status__in=SCHEDULABLE_APPLICATION_STATUSES)
                & Q(opportunity__company__status=CompanyStatus.VERIFIED)
                & Q(student__user__is_active=True, student__user__status=UserStatus.ACTIVE)
                & Q(has_active_interview=False),
                then=Value(True),
            ),
            default=Value(False), output_field=BooleanField(),
        ),
    )


def can_schedule_interview(application):
    return with_interview_availability(Application.objects.filter(pk=application.pk)).values_list(
        "can_schedule_interview", flat=True,
    ).get()


def get_interviews(*, user, application_id):
    application = get_accessible_application(
        user=user,
        application_id=application_id,
    )

    return Interview.objects.filter(
        application=application,
    ).order_by("starts_at", "pk")


def lock_application(*, user, application_id):
    """Use the same lock order as Application Service."""

    if user.role == UserRole.EMPLOYER:
        from apps.companies.staff_rbac import staff_application
        application = staff_application(user, application_id, "RECRUITER")
    else:
        application = get_accessible_application(user=user, application_id=application_id)

    Opportunity.objects.select_for_update().get(
        pk=application.opportunity_id,
    )

    return Application.objects.select_for_update().get(
        pk=application.pk,
    )


def validate_employer(application, actor):
    if actor.role != UserRole.EMPLOYER:
        raise PermissionDenied(
            "Chức năng dành cho doanh nghiệp."
        )

    company = application.opportunity.company

    from apps.companies.staff_rbac import assigned
    if company.user_id != actor.pk and not (application.status in {A.REVIEWING, A.INTERVIEW} and assigned(actor, application, "RECRUITER")):
        raise PermissionDenied(
            "Đơn không thuộc doanh nghiệp của bạn."
        )

    if company.status != CompanyStatus.VERIFIED:
        raise PermissionDenied(
            "Doanh nghiệp chưa được xác minh."
        )


@transaction.atomic
def schedule_interview(
    *,
    actor,
    application_id,
    starts_at,
    mode,
    location_or_link,
    ends_at=None,  # Optional legacy callers; not collected by the scheduling form.
):
    """MD072: Schedule an interview and notify the student."""

    application = lock_application(
        user=actor,
        application_id=application_id,
    )

    validate_employer(application, actor)

    if application.status not in SCHEDULABLE_APPLICATION_STATUSES:
        raise ValidationError(
            "Đơn chưa ở trạng thái phù hợp để tạo lịch."
        )

    student_user = application.student.user

    if (
        not student_user.is_active
        or student_user.status != UserStatus.ACTIVE
    ):
        raise ValidationError(
            "Tài khoản sinh viên không hoạt động."
        )

    if not starts_at:
        raise ValidationError(
            "Vui lòng nhập ngày và giờ phỏng vấn."
        )

    if timezone.is_naive(starts_at) or (ends_at is not None and timezone.is_naive(ends_at)):
        raise ValidationError(
            "Thời gian phải có thông tin múi giờ."
        )

    if starts_at <= timezone.now():
        raise ValidationError(
            "Lịch phỏng vấn phải nằm trong tương lai."
        )

    if ends_at is not None and ends_at <= starts_at:
        raise ValidationError(
            "Thời gian kết thúc phải sau thời gian bắt đầu."
        )

    location_or_link = (location_or_link or "").strip()

    if mode == InterviewMode.ONLINE:
        URLValidator(schemes=["http", "https"])(
            location_or_link
        )

    if Interview.objects.filter(
        application=application,
        status__in=ACTIVE_INTERVIEW_STATUSES,
    ).exists():
        raise ValidationError(
            "Đơn đã có lịch phỏng vấn đang hoạt động."
        )

    interview = Interview(
        application=application,
        starts_at=starts_at,
        ends_at=ends_at,
        mode=mode,
        location_or_link=location_or_link,
        status=S.PENDING,
    )

    interview.full_clean()
    interview.save()

    if application.status == A.SUBMITTED:
        change_application_status(
            application_id=application.pk,
            actor=actor,
            new_status=A.REVIEWING,
            reason="Doanh nghiệp tiếp nhận đơn để lên lịch phỏng vấn.",
        )
        application.status = A.REVIEWING

    if application.status == A.REVIEWING:
        change_application_status(
            application_id=application.pk,
            actor=actor,
            new_status=A.INTERVIEW,
            reason="Doanh nghiệp gửi lịch phỏng vấn.",
        )

    create_notification(
        recipient=student_user,
        notification_type=NotificationType.INTERVIEW,
        title="Bạn có lịch phỏng vấn mới",
        body=(
            f"Doanh nghiệp đã gửi lịch phỏng vấn cho "
            f"cơ hội '{application.opportunity.title}'."
        ),
        target_url=reverse(
            "interviews:list",
            kwargs={"application_id": application.pk},
        ),
    )

    return interview


@transaction.atomic
def update_interview_status(
    *,
    actor,
    application_id,
    interview_id,
    new_status,
):
    """MD065 and MD072: Respond to or manage an interview."""

    application = lock_application(
        user=actor,
        application_id=application_id,
    )

    interview = Interview.objects.select_for_update().get(
        pk=interview_id,
        application=application,
    )

    if actor.role == UserRole.STUDENT:

        if application.status != A.INTERVIEW:
            raise ValidationError(
                "Đơn không còn trong giai đoạn phỏng vấn."
            )

        if interview.status != S.PENDING:
            raise ValidationError(
                "Lịch không còn chờ xác nhận."
            )

        if new_status not in {S.CONFIRMED, S.DECLINED}:
            raise ValidationError(
                "Sinh viên chỉ được xác nhận hoặc từ chối."
            )

        if interview.starts_at <= timezone.now():
            raise ValidationError(
                "Lịch phỏng vấn đã đến hoặc quá thời gian bắt đầu."
            )

        recipient = application.opportunity.company.user

    elif actor.role == UserRole.EMPLOYER:

        validate_employer(application, actor)

        allowed = {
            S.PENDING: {S.CANCELLED},
            S.CONFIRMED: {S.CANCELLED, S.COMPLETED},
        }

        if new_status not in allowed.get(interview.status, set()):
            raise ValidationError(
                "Không được phép cập nhật trạng thái này."
            )

        if new_status == S.COMPLETED:
            if application.status != A.INTERVIEW:
                raise ValidationError(
                    "Đơn không còn trong giai đoạn phỏng vấn."
                )

            if timezone.now() < interview.starts_at:
                raise ValidationError(
                    "Chưa đến giờ bắt đầu phỏng vấn."
                )

        recipient = application.student.user

    else:
        raise PermissionDenied(
            "Bạn không có quyền cập nhật lịch phỏng vấn."
        )

    interview.status = new_status
    interview.full_clean()

    interview.save(
        update_fields=["status", "updated_at"]
    )

    from apps.companies.staff_rbac import notify_staff
    if application.recruiter_id:
        notify_staff(application, "RECRUITER", "Cập nhật lịch phỏng vấn", application.recruiter_id)
    if interview.interviewer_id:
        notify_staff(application, "INTERVIEWER", "Cập nhật lịch phỏng vấn", interview.interviewer_id)
    title = "Cập nhật lịch phỏng vấn"
    body = (
        f"Lịch phỏng vấn cho cơ hội '{application.opportunity.title}' "
        f"đã chuyển sang trạng thái '{interview.get_status_display()}'."
    )
    if actor.role == UserRole.STUDENT and new_status == S.DECLINED:
        title = "Sinh viên đã từ chối lịch phỏng vấn"
        body = (
            f"{application.student.full_name} đã từ chối lịch phỏng vấn "
            f"cho cơ hội '{application.opportunity.title}'. "
            "Bạn có thể gửi lịch mới hoặc từ chối hồ sơ ứng tuyển."
        )
    create_notification(
        recipient=recipient,
        notification_type=NotificationType.INTERVIEW,
        title=title,
        body=body,
        target_url=reverse(
            "interviews:list",
            kwargs={"application_id": application.pk},
        ),
    )

    return interview
