from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile
from apps.opportunities.models import Opportunity
from apps.messaging.models import Message
from apps.interviews.models import Interview
from .models import Application, ApplicationHistory

class ApplicationDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.student_user = User.objects.create_user(email='b5student@example.com', role='STUDENT')
        cls.company_user = User.objects.create_user(email='b5company@example.com', role='EMPLOYER')
        cls.other = User.objects.create_user(email='b5other@example.com', role='STUDENT')
        cls.student = StudentProfile.objects.create(user=cls.student_user, full_name='Student')
        company = CompanyProfile.objects.create(user=cls.company_user, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email='b5company@example.com')
        position = Position.objects.create(name='Developer', field='IT')
        cls.opp = Opportunity.objects.create(company=company, position=position, title='Intern')
        cls.application = Application.objects.create(student=cls.student, opportunity=cls.opp)
    def test_unique_application(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.create(student=self.student, opportunity=self.opp)
    def test_invalid_status(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Application.objects.filter(pk=self.application.pk).update(status='INVALID')
    def test_protect_opportunity(self):
        with self.assertRaises(ProtectedError):
            self.opp.delete()
    def test_history_append_only(self):
        history = ApplicationHistory.objects.create(application=self.application, actor=self.student_user, to_status='SUBMITTED')
        with self.assertRaises(ValidationError):
            history.save()
        with self.assertRaises(ValidationError):
            history.delete()
        with self.assertRaises(ValidationError):
            ApplicationHistory.objects.filter(pk=history.pk).update(reason='changed')
    def test_message_parties(self):
        msg = Message(application=self.application, sender=self.student_user, recipient=self.company_user, body='Hello')
        msg.full_clean()
        msg.save()
        msg.recipient = self.other
        with self.assertRaises(ValidationError):
            msg.full_clean()
    def test_message_same_party_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Message.objects.create(application=self.application, sender=self.student_user, recipient=self.student_user, body='Hello')
    def test_interview_valid(self):
        now = timezone.now()
        interview = Interview(application=self.application, starts_at=now, ends_at=now+timedelta(hours=1), mode='ONLINE', location_or_link='https://example.com')
        interview.full_clean()
        interview.save()
    def test_interview_invalid_time(self):
        now = timezone.now()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Interview.objects.create(application=self.application, starts_at=now, ends_at=now, mode='ONLINE', location_or_link='https://example.com')


# Thu An model regression coverage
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
        history = ApplicationHistory(
            application=self.application,
            from_status=ApplicationStatus.SUBMITTED,
            to_status=ApplicationStatus.SUBMITTED,
            actor=self.employer_user,
        )
        with self.assertRaises(ValidationError):
            history.full_clean()
        with self.assertRaises(ValidationError):
            history.save()
        with self.assertRaises(ValidationError):
            ApplicationHistory.objects.bulk_create([history])
        self.assertFalse(ApplicationHistory.objects.filter(
            application=self.application,
            from_status=ApplicationStatus.SUBMITTED,
            to_status=ApplicationStatus.SUBMITTED,
        ).exists())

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