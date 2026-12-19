
"""Business services for learning applications."""
from django.urls import reverse
from uuid import uuid4

from django.core.files import File
from django.utils import timezone

from apps.opportunities.models import OpportunityStatus
from apps.students.models import StudentProfile, StudentCV
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import UserRole, UserStatus
from apps.companies.models import CompanyStatus
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification
from apps.opportunities.models import Opportunity

from .models import (
    Application,
    ApplicationHistory,
    ApplicationStatus,
    RESERVED_STATUSES,
)


S = ApplicationStatus


EMPLOYER_TRANSITIONS = {
    S.SUBMITTED: {S.REVIEWING, S.REJECTED, S.ACCEPTED},
    S.REVIEWING: {
        S.INTERVIEW,
        S.OFFERED,
        S.REJECTED,
        S.ACCEPTED,
    },
    S.INTERVIEW: {S.OFFERED, S.REJECTED, S.ACCEPTED},
    S.OFFERED: {S.ACCEPTED, S.REJECTED},
    S.ACCEPTED: {
        S.IN_PROGRESS,
    },
}


WITHDRAWABLE_STATUSES = {
    S.SUBMITTED,
    S.REVIEWING,
    S.INTERVIEW,
    S.OFFERED,
    S.ACCEPTED,
}


HIRABLE_STATUSES = {S.SUBMITTED, S.REVIEWING, S.INTERVIEW, S.OFFERED}
HIRABLE_OPPORTUNITY_STATUSES = {
    OpportunityStatus.PUBLISHED, OpportunityStatus.PAUSED,
    OpportunityStatus.CLOSED, OpportunityStatus.EXPIRED,
}


def with_hire_availability(applications):
    from django.db.models import BooleanField, Case, F, Q, Value, When
    from apps.opportunities.capacity import reserved_count_expression
    return applications.annotate(reserved_count=reserved_count_expression("opportunity_id")).annotate(
        can_hire=Case(
            When(
                Q(status__in=HIRABLE_STATUSES, opportunity__status__in=HIRABLE_OPPORTUNITY_STATUSES,
                  opportunity__company__status=CompanyStatus.VERIFIED,
                  student__user__is_active=True, student__user__status=UserStatus.ACTIVE,
                  opportunity__slots__gt=F("reserved_count"))
                & (Q(opportunity__end_date__isnull=True) | Q(opportunity__end_date__gte=timezone.localdate())),
                then=Value(True),
            ), default=Value(False), output_field=BooleanField(),
        )
    )


def can_hire_application(application):
    return with_hire_availability(Application.objects.filter(pk=application.pk)).values_list("can_hire", flat=True).get()


def require_active_user(user):
    """Require an authenticated and active account."""

    if (
        not user
        or not user.is_authenticated
        or not user.is_active
        or user.status != UserStatus.ACTIVE
    ):
        raise PermissionDenied(
            "Tài khoản không có quyền thực hiện thao tác."
        )


def get_student_applications(*, user):
    """Return applications belonging to one student."""

    require_active_user(user)

    if user.role != UserRole.STUDENT:
        raise PermissionDenied(
            "Chức năng dành cho sinh viên."
        )

    return Application.objects.filter(
        student__user=user
    ).select_related(
        "student",
        "opportunity",
        "opportunity__company",
    ).order_by("-submitted_at", "-pk")


def get_employer_applications(*, user):
    """Return applications belonging to one employer."""

    require_active_user(user)

    if user.role != UserRole.EMPLOYER:
        raise PermissionDenied(
            "Chức năng dành cho doanh nghiệp."
        )

    return Application.objects.filter(
        opportunity__company__user=user
    ).select_related(
        "student",
        "opportunity",
        "opportunity__company",
    ).order_by("-submitted_at", "-pk")


def get_accessible_application(*, user, application_id):
    """Retrieve an application using ownership checks."""

    require_active_user(user)

    if user.role == UserRole.STUDENT:
        queryset = get_student_applications(user=user)

    elif user.role == UserRole.EMPLOYER:
        queryset = get_employer_applications(user=user)

    else:
        raise PermissionDenied(
            "Bạn không có quyền truy cập đơn ứng tuyển."
        )

    return queryset.get(pk=application_id)


def validate_transition(
    *,
    application,
    actor,
    new_status,
    reason="",
):
    """Validate ownership and permitted status transitions."""

    require_active_user(actor)

    current_status = application.status

    if new_status not in S.values:
        raise ValidationError(
            "Trạng thái không hợp lệ."
        )

    if current_status == new_status:
        raise ValidationError(
            "Đơn đã ở trạng thái này."
        )

    if actor.role == UserRole.STUDENT:

        if application.student.user_id != actor.pk:
            raise PermissionDenied(
                "Đây không phải đơn ứng tuyển của bạn."
            )

        if (
            new_status == S.WITHDRAWN
            and current_status in WITHDRAWABLE_STATUSES
        ):
            return

        if (
            current_status == S.OFFERED
            and new_status == S.ACCEPTED
        ):
            return

    elif actor.role == UserRole.EMPLOYER:

        company = application.opportunity.company

        if company.user_id != actor.pk:
            from apps.companies.staff_rbac import assigned
            permission = {
                S.SUBMITTED: ("INTAKE", {S.REVIEWING, S.REJECTED}),
                S.REVIEWING: ("RECRUITER", {S.INTERVIEW, S.REJECTED}),
                S.INTERVIEW: ("INTERVIEWER", {S.ACCEPTED, S.REJECTED}),
                S.ACCEPTED: ("MENTOR", {S.IN_PROGRESS}),
            }.get(current_status)
            if not permission or new_status not in permission[1] or not assigned(actor, application, permission[0]):
                raise PermissionDenied

        if company.status != CompanyStatus.VERIFIED:
            raise PermissionDenied(
                "Doanh nghiệp chưa được xác minh."
            )

        allowed = EMPLOYER_TRANSITIONS.get(
            current_status,
            set(),
        )

        if new_status in allowed:
            return

    elif actor.role == UserRole.ADMIN:

        if (
            current_status == S.IN_PROGRESS
            and new_status == S.CANCELLED
        ):
            if not (reason or "").strip():
                raise ValidationError(
                    "Phải cung cấp lý do hủy học việc."
                )

            return

    else:
        raise PermissionDenied(
            "Vai trò không hợp lệ."
        )

    raise ValidationError(
        "Không được phép chuyển sang trạng thái này."
    )


@transaction.atomic
def change_application_status(
    *,
    application_id,
    actor,
    new_status,
    reason="",
):
    """Change status, save history and notify participants."""

    require_active_user(actor)

    reason = (reason or "").strip()

    opportunity_id = Application.objects.values_list(
        "opportunity_id",
        flat=True,
    ).get(pk=application_id)

    # Lock the opportunity before locking its application.
    opportunity = Opportunity.objects.select_for_update().get(
        pk=opportunity_id
    )

    application = Application.objects.select_for_update().get(
        pk=application_id
    )

    validate_transition(
        application=application,
        actor=actor,
        new_status=new_status,
        reason=reason,
    )

    old_status = application.status

    if new_status == S.ACCEPTED:
        if opportunity.status not in HIRABLE_OPPORTUNITY_STATUSES or (
            opportunity.end_date and opportunity.end_date < timezone.localdate()
        ):
            raise ValidationError("Tin học việc không còn đủ điều kiện nhận sinh viên.")
        if not application.student.user.is_active or application.student.user.status != UserStatus.ACTIVE:
            raise ValidationError("Tài khoản sinh viên không hoạt động.")
        company = opportunity.company
        if company.status != CompanyStatus.VERIFIED:
            raise ValidationError("Doanh nghiệp chưa được xác minh.")
        require_active_user(company.user)

        reserved_count = Application.objects.filter(
            opportunity=opportunity,
            status__in=RESERVED_STATUSES,
        ).exclude(
            pk=application.pk
        ).count()

        if not opportunity.slots or reserved_count >= opportunity.slots:
            raise ValidationError(
                "Cơ hội học việc đã đủ số lượng."
            )

    application.status = new_status

    application.full_clean()

    application.save(
        update_fields=["status", "updated_at"]
    )

    ApplicationHistory.objects.create(
        application=application,
        from_status=old_status,
        to_status=new_status,
        actor=actor,
        reason=reason,
    )

    # Preserve past confirmed interviews as completed; cancel outstanding appointments.
    if new_status == S.ACCEPTED:
        from apps.interviews.models import Interview, InterviewStatus
        now = timezone.now()
        interviews = Interview.objects.filter(application=application)
        interviews.filter(status=InterviewStatus.CONFIRMED, starts_at__lte=now).update(
            status=InterviewStatus.COMPLETED, updated_at=now
        )
        interviews.filter(status__in=[InterviewStatus.PENDING, InterviewStatus.CONFIRMED]).update(
            status=InterviewStatus.CANCELLED, updated_at=now
        )

    # Closed applications cannot retain active interviews.
    if new_status in {S.WITHDRAWN, S.REJECTED}:
        from apps.interviews.models import Interview, InterviewStatus
        Interview.objects.filter(
            application=application,
            status__in=[InterviewStatus.PENDING, InterviewStatus.CONFIRMED],
        ).update(status=InterviewStatus.CANCELLED, updated_at=timezone.now())

    recipients = {
        application.student.user_id:
            application.student.user,
        application.opportunity.company.user_id:
            application.opportunity.company.user,
    }

    for recipient_id, recipient in recipients.items():

        if recipient_id == actor.pk:
            continue

        create_notification(
            recipient=recipient,
            notification_type=NotificationType.APPLICATION,
            title=("Doanh nghiệp đã từ chối hồ sơ ứng tuyển"
                   if new_status == S.REJECTED else
                   "Doanh nghiệp đã nhận bạn vào học việc"
                   if new_status == S.ACCEPTED and actor.role == UserRole.EMPLOYER
                   else "Cập nhật trạng thái ứng tuyển"),
            target_url=reverse(
    "applications:detail",
    kwargs={"pk": application.pk},
),
            body=(
                (f"Doanh nghiệp {application.opportunity.company.name} đã từ chối hồ sơ "
                 f"ứng tuyển cho cơ hội '{application.opportunity.title}'." +
                 (f" Lý do: {reason}" if reason else ""))
                if new_status == S.REJECTED else
                (f"Doanh nghiệp {application.opportunity.company.name} đã nhận bạn vào học việc cho cơ hội '{application.opportunity.title}'.")
                if new_status == S.ACCEPTED and actor.role == UserRole.EMPLOYER else
                (f"Đơn ứng tuyển cho cơ hội '{application.opportunity.title}' "
                 f"đã chuyển sang trạng thái '{application.get_status_display()}'.")
            ),
        )

    return application


def withdraw_application(
    *,
    application_id,
    actor,
    reason="",
):
    """Withdraw an application before learning starts."""

    require_active_user(actor)

    if actor.role != UserRole.STUDENT:
        raise PermissionDenied(
            "Chỉ sinh viên được rút đơn."
        )

    return change_application_status(
        application_id=application_id,
        actor=actor,
        new_status=S.WITHDRAWN,
        reason=reason,
    )



def accept_application_offer(
    *,
    application_id,
    actor,
):
    """Accept an employer's learning offer."""

    require_active_user(actor)

    if actor.role != UserRole.STUDENT:
        raise PermissionDenied(
            "Chỉ sinh viên được chấp nhận đề nghị."
        )

    return change_application_status(
        application_id=application_id,
        actor=actor,
        new_status=S.ACCEPTED,
    )

def submit_application(
    *,
    actor,
    opportunity_id,
    cv_id=None,
    cover_note="",
):
    """MD060: Submit a learning application."""

    require_active_user(actor)

    if actor.role != UserRole.STUDENT:
        raise PermissionDenied(
            "Chỉ sinh viên được gửi yêu cầu học việc."
        )

    saved_file_name = None
    storage = Application._meta.get_field(
        "cv_file_snapshot"
    ).storage

    try:
        with transaction.atomic():

            student = StudentProfile.objects.filter(
                user=actor
            ).first()

            if student is None:
                raise ValidationError(
                    "Bạn cần hoàn thiện hồ sơ sinh viên."
                )

            opportunity = (
                Opportunity.objects
                .select_for_update()
                .get(pk=opportunity_id)
            )

            company = opportunity.company

            if opportunity.status != OpportunityStatus.PUBLISHED:
                raise ValidationError(
                    "Tin học việc không còn nhận ứng tuyển."
                )

            if (
                (opportunity.deadline and opportunity.deadline < timezone.localdate())
                or (opportunity.end_date and opportunity.end_date < timezone.localdate())
            ):
                raise ValidationError(
                    "Tin học việc đã hết hạn ứng tuyển."
                )

            if company.status != CompanyStatus.VERIFIED:
                raise ValidationError(
                    "Doanh nghiệp chưa được xác minh."
                )

            if (
                not company.user.is_active
                or company.user.status != UserStatus.ACTIVE
            ):
                raise ValidationError(
                    "Tài khoản doanh nghiệp không hoạt động."
                )

            # Withdrawn attempts remain immutable history; create a fresh
            # application (and fresh CV snapshot) for each permitted retry.
            if Application.objects.filter(
                student=student,
                opportunity=opportunity,
            ).exclude(status=S.WITHDRAWN).exists():
                raise ValidationError(
                    "Bạn đã có đơn ứng tuyển cho cơ hội này. Chỉ có thể gửi lại sau khi rút đơn."
                )

            reserved_count = Application.objects.filter(
                opportunity=opportunity,
                status__in=RESERVED_STATUSES,
            ).count()

            if reserved_count >= opportunity.slots:
                raise ValidationError(
                    "Cơ hội học việc đã đủ số lượng."
                )

            application = Application(
                student=student,
                opportunity=opportunity,
                cover_note=(cover_note or "").strip(),
                status=S.SUBMITTED,
            )

            if cv_id is not None:

                cv = StudentCV.objects.filter(
                    pk=cv_id,
                    student=student,
                ).first()

                if cv is None:
                    raise ValidationError(
                        "CV không tồn tại hoặc không thuộc bạn."
                    )

                if not cv.file:
                    raise ValidationError(
                        "CV không có tệp đính kèm."
                    )

                try:
                    with cv.file.open("rb") as source:
                        application.cv_file_snapshot.save(
                            f"{uuid4().hex}.pdf",
                            File(source),
                            save=False,
                        )

                    saved_file_name = (
                        application.cv_file_snapshot.name
                    )

                except OSError as exc:
                    raise ValidationError(
                        "Không thể đọc tệp CV."
                    ) from exc

            application.full_clean()
            application.save()

            ApplicationHistory.objects.create(
                application=application,
                from_status=None,
                to_status=S.SUBMITTED,
                actor=actor,
                reason="Sinh viên gửi yêu cầu học việc.",
            )

            create_notification(
                recipient=company.user,
                notification_type=NotificationType.APPLICATION,
                title="Yêu cầu học việc mới",
                target_url=reverse(
    "applications:detail",
    kwargs={"pk": application.pk},
),
                body=(
                    f"Sinh viên {student.full_name} "
                    f"đã ứng tuyển cơ hội "
                    f"'{opportunity.title}'."
                ),
            )

            from apps.companies.staff_rbac import notify_staff
            notify_staff(application, "INTAKE", "Hồ sơ mới cần sơ duyệt")
            return application

    except Exception:
        if saved_file_name:
            storage.delete(saved_file_name)

        raise
