from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from apps.accounts.models import UserStatus
from apps.companies.models import CompanyStatus
from apps.opportunities.models import OpportunityStatus

from .models import (
    Application,
    ApplicationHistory,
    ApplicationStatus,
)
from .test_helpers import (
    create_shared_test_data,
    create_test_application,
)


# ============================================================
# SHARED TEST DATA
# ============================================================

class SharedTestDataTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()

    def test_shared_data_created_successfully(self):
        self.assertEqual(
            self.data["student1"].user.status,
            UserStatus.ACTIVE,
        )

        self.assertEqual(
            self.data["company1"].status,
            CompanyStatus.VERIFIED,
        )

        self.assertEqual(
            self.data["opportunity1"].status,
            OpportunityStatus.PUBLISHED,
        )

        self.assertEqual(
            self.data["application1"].status,
            ApplicationStatus.SUBMITTED,
        )

        self.assertEqual(Application.objects.count(), 1)

        self.assertEqual(
            self.data["application1"].student,
            self.data["student1"],
        )

        self.assertEqual(
            self.data["application1"].opportunity,
            self.data["opportunity1"],
        )


# ============================================================
# APPLICATION MODEL TESTS
# ============================================================

class ApplicationModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):


        cls.data = create_shared_test_data()

        cls.student1 = cls.data["student1"]
        cls.student2 = cls.data["student2"]

        cls.opportunity1 = cls.data["opportunity1"]
        cls.opportunity2 = cls.data["opportunity2"]

        cls.application = cls.data["application1"]

    # APP01
    def test_01_create_valid_application(self):
        self.assertIsNotNone(self.application.pk)

        self.assertEqual(
            self.application.student_id,
            self.student1.pk,
        )

        self.assertEqual(
            self.application.opportunity_id,
            self.opportunity1.pk,
        )

        self.assertIsNotNone(self.application.submitted_at)

    # APP02
    def test_02_default_status_is_submitted(self):
        application = Application.objects.create(
            student=self.student2,
            opportunity=self.opportunity1,
        )

        self.assertEqual(
            application.status,
            ApplicationStatus.SUBMITTED,
        )

    # APP03
    def test_03_duplicate_application_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Application.objects.create(
                    student=self.student1,
                    opportunity=self.opportunity1,
                )

    # APP04
    def test_04_student_can_apply_to_another_opportunity(self):
        application = create_test_application(
            student=self.student1,
            opportunity=self.opportunity2,
        )

        self.assertIsNotNone(application.pk)

        self.assertEqual(
            Application.objects.filter(
                student=self.student1
            ).count(),
            2,
        )

    # APP05
    def test_05_other_student_can_apply_same_opportunity(self):
        application = create_test_application(
            student=self.student2,
            opportunity=self.opportunity1,
        )

        self.assertIsNotNone(application.pk)

        self.assertEqual(
            Application.objects.filter(
                opportunity=self.opportunity1
            ).count(),
            2,
        )

    # APP06
    def test_06_invalid_status_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Application.objects.create(
                    student=self.student2,
                    opportunity=self.opportunity1,
                    status="INVALID_STATUS",
                )

    # APP07
    def test_07_student_with_application_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.student1.delete()

    # APP08
    def test_08_opportunity_with_application_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.opportunity1.delete()


# ============================================================
# APPLICATION HISTORY MODEL TESTS
# ============================================================

class ApplicationHistoryModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.data = create_shared_test_data()

        cls.application = cls.data["application1"]
        cls.student_user = cls.data["student1"].user
        cls.employer_user = cls.data["company1"].user

    # APP09
    def test_09_create_initial_history(self):
        history = ApplicationHistory.objects.create(
            application=self.application,
            from_status=None,
            to_status=ApplicationStatus.SUBMITTED,
            actor=self.student_user,
            reason="Initial submission",
        )

        self.assertIsNotNone(history.pk)
        self.assertIsNone(history.from_status)

        self.assertEqual(
            history.to_status,
            ApplicationStatus.SUBMITTED,
        )

    # APP10
    def test_10_create_status_change_history(self):
        history = ApplicationHistory.objects.create(
            application=self.application,
            from_status=ApplicationStatus.SUBMITTED,
            to_status=ApplicationStatus.REVIEWING,
            actor=self.employer_user,
            reason="Employer reviewing application",
        )

        self.assertEqual(
            history.from_status,
            ApplicationStatus.SUBMITTED,
        )

        self.assertEqual(
            history.to_status,
            ApplicationStatus.REVIEWING,
        )

        self.assertEqual(
            history.actor,
            self.employer_user,
        )

    # APP11
    def test_11_same_status_history_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ApplicationHistory.objects.create(
                    application=self.application,
                    from_status=ApplicationStatus.SUBMITTED,
                    to_status=ApplicationStatus.SUBMITTED,
                    actor=self.employer_user,
                )

    # APP12
    def test_12_invalid_from_status_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ApplicationHistory.objects.create(
                    application=self.application,
                    from_status="INVALID",
                    to_status=ApplicationStatus.REVIEWING,
                    actor=self.employer_user,
                )

    # APP13
    def test_13_invalid_to_status_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ApplicationHistory.objects.create(
                    application=self.application,
                    from_status=ApplicationStatus.SUBMITTED,
                    to_status="INVALID",
                    actor=self.employer_user,
                )

    # APP14
    def test_14_application_with_history_is_protected(self):
        ApplicationHistory.objects.create(
            application=self.application,
            from_status=None,
            to_status=ApplicationStatus.SUBMITTED,
            actor=self.student_user,
        )

        with self.assertRaises(ProtectedError):
            self.application.delete()

    # APP15
    def test_15_history_actor_is_protected(self):
        ApplicationHistory.objects.create(
            application=self.application,
            from_status=ApplicationStatus.SUBMITTED,
            to_status=ApplicationStatus.REVIEWING,
            actor=self.employer_user,
        )

        with self.assertRaises(ProtectedError):
            self.employer_user.delete()