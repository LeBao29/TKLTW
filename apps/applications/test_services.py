
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserStatus
from apps.companies.models import CompanyStatus
from apps.opportunities.models import OpportunityStatus
from apps.notifications.models import Notification

from .models import Application, ApplicationHistory, ApplicationStatus
from .test_helpers import (
    create_shared_test_data,
    create_test_application,
    create_test_user,
)
from .services import (
    submit_application,
    change_application_status,
    withdraw_application,
    accept_application_offer,
    get_student_applications,
    get_employer_applications,
    get_accessible_application,
)

S = ApplicationStatus


class ApplicationServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()

        cls.student1 = data["student1"]
        cls.student2 = data["student2"]
        cls.company1 = data["company1"]
        cls.company2 = data["company2"]
        cls.opportunity1 = data["opportunity1"]
        cls.opportunity2 = data["opportunity2"]
        cls.application = data["application1"]
        cls.admin = data["admin"]

    def submit(self, **extra):
        params = {
            "actor": self.student2.user,
            "opportunity_id": self.opportunity1.pk,
            "cover_note": "Test application",
        }
        params.update(extra)
        return submit_application(**params)

    def transition(self, status, actor=None, reason=""):
        return change_application_status(
            application_id=self.application.pk,
            actor=actor or self.company1.user,
            new_status=status,
            reason=reason,
        )

    def assert_status(self, status):
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, status)

    # AS01
    def test_01_submit_success(self):
        application = self.submit()

        self.assertEqual(application.status, S.SUBMITTED)
        self.assertEqual(application.student, self.student2)
        self.assertEqual(application.opportunity, self.opportunity1)

        history = ApplicationHistory.objects.get(
            application=application
        )
        self.assertIsNone(history.from_status)
        self.assertEqual(history.to_status, S.SUBMITTED)
        self.assertEqual(history.actor, self.student2.user)

        notification = Notification.objects.get(
            recipient=self.company1.user
        )
        self.assertEqual(
            notification.target_url,
            reverse(
                "applications:detail",
                kwargs={"pk": application.pk},
            ),
        )

    # AS02
    def test_02_duplicate_application(self):
        with self.assertRaises(ValidationError):
            self.submit(actor=self.student1.user)

        self.assertEqual(Application.objects.count(), 1)

    # AS03
    def test_03_employer_cannot_submit(self):
        with self.assertRaises(PermissionDenied):
            self.submit(actor=self.company1.user)

    # AS04
    def test_04_locked_student_cannot_submit(self):
        user = self.student2.user
        user.status = UserStatus.LOCKED
        user.save(update_fields=["status"])

        with self.assertRaises(PermissionDenied):
            self.submit(actor=user)

    # AS05
    def test_05_missing_student_profile(self):
        user = create_test_user(
            email="no-profile@example.com"
        )

        with self.assertRaises(ValidationError):
            self.submit(actor=user)

    # AS06
    def test_06_unpublished_opportunity(self):
        self.opportunity1.status = OpportunityStatus.DRAFT
        self.opportunity1.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.submit()

    # AS07
    def test_07_expired_deadline(self):
        self.opportunity1.deadline = (
            timezone.localdate() - timedelta(days=1)
        )
        self.opportunity1.save(update_fields=["deadline"])

        with self.assertRaises(ValidationError):
            self.submit()

    # AS08
    def test_08_unverified_company(self):
        self.company1.status = CompanyStatus.PENDING
        self.company1.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.submit()

    # AS09
    def test_09_inactive_employer(self):
        user = self.company1.user
        user.is_active = False
        user.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            self.submit()

    # AS10
    def test_10_full_opportunity(self):
        self.opportunity1.slots = 1
        self.opportunity1.save(update_fields=["slots"])

        self.application.status = S.ACCEPTED
        self.application.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.submit()

    # AS11
    def test_11_invalid_cv(self):
        with self.assertRaises(ValidationError):
            self.submit(cv_id=999999)

    # AS12
    def test_12_cover_note_is_trimmed(self):
        application = self.submit(
            cover_note="  Hello company  "
        )
        self.assertEqual(
            application.cover_note,
            "Hello company",
        )

    # AS13
    def test_13_full_workflow_until_in_progress(self):
        self.transition(S.REVIEWING)
        self.transition(S.OFFERED)

        accept_application_offer(
            application_id=self.application.pk,
            actor=self.student1.user,
        )

        self.transition(S.IN_PROGRESS)
        self.assert_status(S.IN_PROGRESS)

        self.assertEqual(
            ApplicationHistory.objects.filter(
                application=self.application
            ).count(),
            4,
        )
        self.assertEqual(Notification.objects.count(), 4)

    # AS14
    def test_14_invalid_transition(self):
        with self.assertRaises(ValidationError):
            self.transition(S.IN_PROGRESS)

        self.assert_status(S.SUBMITTED)

    # AS15
    def test_15_other_employer_cannot_update(self):
        with self.assertRaises(PermissionDenied):
            self.transition(
                S.REVIEWING,
                actor=self.company2.user,
            )

        self.assert_status(S.SUBMITTED)

    # AS16
    def test_16_student_cannot_review(self):
        with self.assertRaises(ValidationError):
            self.transition(
                S.REVIEWING,
                actor=self.student1.user,
            )

    # AS17
    def test_17_student_can_withdraw(self):
        withdraw_application(
            application_id=self.application.pk,
            actor=self.student1.user,
            reason="Personal reason",
        )

        self.assert_status(S.WITHDRAWN)

    # AS18
    def test_18_other_student_cannot_withdraw(self):
        with self.assertRaises(PermissionDenied):
            withdraw_application(
                application_id=self.application.pk,
                actor=self.student2.user,
            )

        self.assert_status(S.SUBMITTED)

    # AS19
    def test_19_cannot_withdraw_after_start(self):
        self.application.status = S.IN_PROGRESS
        self.application.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            withdraw_application(
                application_id=self.application.pk,
                actor=self.student1.user,
            )

        self.assert_status(S.IN_PROGRESS)

    # AS20
    def test_20_employer_can_reject(self):
        self.transition(S.REVIEWING)
        self.transition(S.REJECTED)
        self.assert_status(S.REJECTED)

    # AS21
    def test_21_accept_requires_offer(self):
        with self.assertRaises(ValidationError):
            accept_application_offer(
                application_id=self.application.pk,
                actor=self.student1.user,
            )

    # AS22
    def test_22_accept_rejects_full_opportunity(self):
        self.opportunity1.slots = 1
        self.opportunity1.save(update_fields=["slots"])

        create_test_application(
            student=self.student2,
            opportunity=self.opportunity1,
            status=S.ACCEPTED,
        )

        self.application.status = S.OFFERED
        self.application.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            accept_application_offer(
                application_id=self.application.pk,
                actor=self.student1.user,
            )

        self.assert_status(S.OFFERED)

    # AS23
    def test_23_admin_cancel_requires_reason(self):
        self.application.status = S.IN_PROGRESS
        self.application.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.transition(
                S.CANCELLED,
                actor=self.admin,
            )

        self.assert_status(S.IN_PROGRESS)

    # AS24
    def test_24_admin_can_cancel_with_reason(self):
        self.application.status = S.IN_PROGRESS
        self.application.save(update_fields=["status"])

        self.transition(
            S.CANCELLED,
            actor=self.admin,
            reason="Approved cancellation",
        )

        self.assert_status(S.CANCELLED)
        self.assertEqual(Notification.objects.count(), 2)

    # AS25
    def test_25_student_list_is_private(self):
        applications = get_student_applications(
            user=self.student2.user
        )

        self.assertEqual(applications.count(), 0)

    # AS26
    def test_26_employer_list_is_private(self):
        applications = get_employer_applications(
            user=self.company2.user
        )

        self.assertEqual(applications.count(), 0)

    # AS27
    def test_27_outsider_cannot_access_application(self):
        for user in [
            self.student2.user,
            self.company2.user,
        ]:
            with self.subTest(user=user.email):
                with self.assertRaises(Application.DoesNotExist):
                    get_accessible_application(
                        user=user,
                        application_id=self.application.pk,
                    )

    # AS28
    def test_28_submit_rolls_back_on_notification_error(self):
        with patch(
            "apps.applications.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.submit()

        self.assertEqual(Application.objects.count(), 1)
        self.assertEqual(ApplicationHistory.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    # AS29
    def test_29_transition_rolls_back_on_notification_error(self):
        with patch(
            "apps.applications.services.create_notification",
            side_effect=RuntimeError("Notification failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.transition(S.REVIEWING)

        self.assert_status(S.SUBMITTED)
        self.assertEqual(ApplicationHistory.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    # AS30
    def test_30_can_reapply_repeatedly_after_withdrawal(self):
        current = self.application
        attempt_ids = [current.pk]
        for idx in range(3):
            withdraw_application(
                application_id=current.pk, actor=self.student1.user,
                reason="Rút đơn để nộp hồ sơ mới",
            )
            current.refresh_from_db()
            self.assertEqual(current.status, S.WITHDRAWN)
            current = self.submit(actor=self.student1.user, cover_note=f"Attempt {idx}")
            self.assertEqual(current.status, S.SUBMITTED)
            self.assertNotIn(current.pk, attempt_ids)
            attempt_ids.append(current.pk)
            self.assertEqual(current.cover_note, f"Attempt {idx}")
            self.assertTrue(ApplicationHistory.objects.filter(application=current, to_status=S.SUBMITTED).exists())
            with self.assertRaises(ValidationError):
                self.submit(actor=self.student1.user)
        self.assertEqual(Application.objects.filter(student=self.student1, opportunity=self.opportunity1, status=S.WITHDRAWN).count(), 3)
        self.assertEqual(Application.objects.filter(student=self.student1, opportunity=self.opportunity1).exclude(status=S.WITHDRAWN).count(), 1)

    def test_31_withdrawn_application_does_not_bypass_closed_opportunity(self):
        withdraw_application(application_id=self.application.pk, actor=self.student1.user)
        self.opportunity1.status = OpportunityStatus.PAUSED
        self.opportunity1.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            self.submit(actor=self.student1.user)
        self.assert_status(S.WITHDRAWN)

    def test_32_withdrawal_cancels_active_interview(self):
        from apps.interviews.models import Interview, InterviewStatus
        start = timezone.now() + timedelta(days=1)
        interview = Interview.objects.create(
            application=self.application, starts_at=start, ends_at=start+timedelta(hours=1),
            mode="ONLINE", location_or_link="https://example.com", status=InterviewStatus.CONFIRMED,
        )
        withdraw_application(application_id=self.application.pk, actor=self.student1.user)
        interview.refresh_from_db()
        self.assertEqual(interview.status, InterviewStatus.CANCELLED)
