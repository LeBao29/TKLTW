from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.applications.models import Application
from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.students.models import StudentProfile
from apps.opportunities.models import Opportunity
from .models import Progress, Evaluation


class ProgressTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        student = StudentProfile.objects.create(user=User.objects.create_user(email='b6student@example.com', role='STUDENT'), full_name='Student')
        cls.reviewer = User.objects.create_user(email='b6company@example.com', role='EMPLOYER')
        company = CompanyProfile.objects.create(user=cls.reviewer, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email=cls.reviewer.email)
        position = Position.objects.create(name='Developer', field='IT')
        opp = Opportunity.objects.create(company=company, position=position, title='Intern')
        cls.application = Application.objects.create(student=student, opportunity=opp, status='IN_PROGRESS')
        cls.other = Application.objects.create(student=student, opportunity=Opportunity.objects.create(company=company, position=position, title='Other'))
        cls.progress = Progress.objects.create(application=cls.application, report_date=date(2026,12,5), content='Report', progress_percent=50)

    def test_progress_valid(self):
        self.progress.full_clean()

    def test_progress_percent_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Progress.objects.filter(pk=self.progress.pk).update(progress_percent=101)

    def test_progress_requires_active_application(self):
        with self.assertRaises(ValidationError):
            Progress(application=self.other, report_date=date(2026,12,5), content='Report', progress_percent=0).full_clean()

    def test_evaluation_same_application(self):
        with self.assertRaises(ValidationError):
            Evaluation(application=self.other, progress=self.progress, reviewer=self.reviewer, comment='Review').full_clean()

    def test_one_final(self):
        Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Final', is_final=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Again', is_final=True)

    def test_score_range(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evaluation.objects.create(application=self.application, reviewer=self.reviewer, comment='Review', score=101)


# Thu An model regression coverage
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from apps.applications.models import ApplicationStatus
from apps.applications.test_helpers import (
    create_shared_test_data,
    create_test_application,
)

from .models import Progress, Evaluation


# ============================================================
# SHARED BASE TEST CLASS
# ============================================================

class LearningTestBase(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.data = create_shared_test_data()

        cls.application = cls.data["application1"]

        cls.application.status = ApplicationStatus.IN_PROGRESS
        cls.application.save(update_fields=["status"])

        cls.student_user = cls.data["student1"].user
        cls.employer_user = cls.data["company1"].user
        cls.other_employer = cls.data["company2"].user

    def build_progress(self, **extra):
        defaults = {
            "application": self.application,
            "report_date": timezone.localdate(),
            "content": "Completed programming tasks.",
            "progress_percent": 50,
        }

        defaults.update(extra)

        return Progress(**defaults)

    def create_progress(self, **extra):
        progress = self.build_progress(**extra)

        progress.full_clean()
        progress.save()

        return progress

    def create_other_application(self):
        return create_test_application(
            student=self.data["student2"],
            opportunity=self.data["opportunity2"],
            status=ApplicationStatus.IN_PROGRESS,
        )


# ============================================================
# PROGRESS MODEL TESTS
# ============================================================

class ProgressModelTests(LearningTestBase):

    # PRO01
    def test_01_create_valid_progress(self):
        progress = self.create_progress()

        self.assertIsNotNone(progress.pk)

        self.assertEqual(
            progress.application,
            self.application,
        )

        self.assertEqual(
            progress.progress_percent,
            50,
        )

    # PRO02
    def test_02_initial_progress_percent_explicit(self):
        progress = Progress(
            application=self.application,
            content="Initial learning report.",
            report_date=timezone.localdate(),
            progress_percent=0,
        )

        progress.full_clean()
        progress.save()

        self.assertEqual(progress.progress_percent, 0)

    # PRO03
    def test_03_zero_percent_is_valid(self):
        progress = self.create_progress(
            progress_percent=0,
        )

        self.assertEqual(progress.progress_percent, 0)

    # PRO04
    def test_04_one_hundred_percent_is_valid(self):
        progress = self.create_progress(
            progress_percent=100,
        )

        self.assertEqual(progress.progress_percent, 100)

    # PRO05
    def test_05_negative_progress_rejected(self):
        progress = self.build_progress(
            progress_percent=-1,
        )

        with self.assertRaises(ValidationError):
            progress.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                progress.save()

    # PRO06
    def test_06_progress_above_one_hundred_rejected(self):
        progress = self.build_progress(
            progress_percent=101,
        )

        with self.assertRaises(ValidationError):
            progress.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                progress.save()

    # PRO07
    def test_07_empty_content_rejected(self):
        progress = self.build_progress(
            content="",
        )

        with self.assertRaises(ValidationError) as context:
            progress.full_clean()

        self.assertIn(
            "content",
            context.exception.message_dict,
        )

    # PRO08
    def test_08_whitespace_content_rejected(self):
        progress = self.build_progress(
            content="   ",
        )

        with self.assertRaises(ValidationError) as context:
            progress.full_clean()

        self.assertIn(
            "content",
            context.exception.message_dict,
        )

    # PRO09
    def test_09_future_report_date_rejected(self):
        progress = self.build_progress(
            report_date=timezone.localdate()
            + timedelta(days=1),
        )

        with self.assertRaises(ValidationError):
            progress.full_clean()

    # PRO10
    def test_10_progress_requires_in_progress_application(self):
        invalid_statuses = [
            status
            for status in ApplicationStatus.values
            if status != ApplicationStatus.IN_PROGRESS
        ]

        for status in invalid_statuses:
            with self.subTest(status=status):
                self.application.status = status
                self.application.save(update_fields=["status"])

                progress = self.build_progress()

                with self.assertRaises(ValidationError):
                    progress.full_clean()

    # PRO11
    def test_11_filter_progress_by_application(self):
        progress1 = self.create_progress()

        application2 = self.create_other_application()

        progress2 = self.create_progress(
            application=application2,
        )

        entries = Progress.objects.filter(
            application=self.application,
        )

        self.assertEqual(entries.count(), 1)
        self.assertIn(progress1, entries)
        self.assertNotIn(progress2, entries)

    # PRO12
    def test_12_progress_ordered_newest_first(self):
        today = timezone.localdate()

        newer = self.create_progress(
            report_date=today,
        )

        older = self.create_progress(
            report_date=today - timedelta(days=1),
        )

        from apps.progress.services import get_progress_entries

        entries = list(get_progress_entries(
            user=self.student_user,
            application_id=self.application.pk,
        ))

        self.assertEqual(entries, [newer, older])

    # PRO13
    def test_13_application_with_progress_is_protected(self):
        self.create_progress()

        with self.assertRaises(ProtectedError):
            self.application.delete()


# ============================================================
# EVALUATION MODEL TESTS
# ============================================================

class EvaluationModelTests(LearningTestBase):

    def build_evaluation(self, **extra):
        defaults = {
            "application": self.application,
            "reviewer": self.employer_user,
            "comment": "Good learning performance.",
            "score": Decimal("85.00"),
            "is_final": False,
        }

        defaults.update(extra)

        return Evaluation(**defaults)

    def create_evaluation(self, **extra):
        evaluation = self.build_evaluation(**extra)

        evaluation.full_clean()
        evaluation.save()

        return evaluation

    # EVA01
    def test_01_create_valid_evaluation(self):
        progress = self.create_progress()

        evaluation = self.create_evaluation(
            progress=progress,
        )

        self.assertIsNotNone(evaluation.pk)

        self.assertEqual(
            evaluation.application,
            self.application,
        )

        self.assertEqual(
            evaluation.progress,
            progress,
        )

        self.assertEqual(
            evaluation.reviewer,
            self.employer_user,
        )

    # EVA02
    def test_02_evaluation_without_progress_is_valid(self):
        evaluation = self.create_evaluation(
            progress=None,
        )

        self.assertIsNone(evaluation.progress)

    # EVA03
    def test_03_evaluation_without_score_is_valid(self):
        evaluation = self.create_evaluation(
            score=None,
        )

        self.assertIsNone(evaluation.score)

    # EVA04
    def test_04_zero_score_is_valid(self):
        evaluation = self.create_evaluation(
            score=Decimal("0.00"),
        )

        self.assertEqual(
            evaluation.score,
            Decimal("0.00"),
        )

    # EVA05
    def test_05_one_hundred_score_is_valid(self):
        evaluation = self.create_evaluation(
            score=Decimal("100.00"),
        )

        self.assertEqual(
            evaluation.score,
            Decimal("100.00"),
        )

    # EVA06
    def test_06_negative_score_rejected(self):
        evaluation = self.build_evaluation(
            score=Decimal("-0.01"),
        )

        with self.assertRaises(ValidationError):
            evaluation.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                evaluation.save()

    # EVA07
    def test_07_score_above_one_hundred_rejected(self):
        evaluation = self.build_evaluation(
            score=Decimal("100.01"),
        )

        with self.assertRaises(ValidationError):
            evaluation.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                evaluation.save()

    # EVA08
    def test_08_decimal_score_saved_correctly(self):
        evaluation = self.create_evaluation(
            score=Decimal("87.50"),
        )

        evaluation.refresh_from_db()

        self.assertEqual(
            evaluation.score,
            Decimal("87.50"),
        )

    # EVA09
    def test_09_empty_comment_rejected(self):
        evaluation = self.build_evaluation(
            comment="",
        )

        with self.assertRaises(ValidationError) as context:
            evaluation.full_clean()

        self.assertIn(
            "comment",
            context.exception.message_dict,
        )

    # EVA10
    def test_10_whitespace_comment_rejected(self):
        evaluation = self.build_evaluation(
            comment="   ",
        )

        with self.assertRaises(ValidationError) as context:
            evaluation.full_clean()

        self.assertIn(
            "comment",
            context.exception.message_dict,
        )

    # EVA11
    def test_11_unrelated_employer_rejected(self):
        evaluation = self.build_evaluation(
            reviewer=self.other_employer,
        )

        with self.assertRaises(ValidationError) as context:
            evaluation.full_clean()

        self.assertIn(
            "reviewer",
            context.exception.message_dict,
        )

    # EVA12
    def test_12_student_cannot_review_own_application(self):
        evaluation = self.build_evaluation(
            reviewer=self.student_user,
        )

        with self.assertRaises(ValidationError) as context:
            evaluation.full_clean()

        self.assertIn(
            "reviewer",
            context.exception.message_dict,
        )

    # EVA13
    def test_13_progress_from_other_application_rejected(self):
        application2 = self.create_other_application()

        progress2 = self.create_progress(
            application=application2,
        )

        evaluation = self.build_evaluation(
            progress=progress2,
        )

        with self.assertRaises(ValidationError) as context:
            evaluation.full_clean()

        self.assertIn(
            "progress",
            context.exception.message_dict,
        )

    # EVA14
    def test_14_create_final_evaluation(self):
        evaluation = self.create_evaluation(
            is_final=True,
            progress=None,
            score=Decimal("95.00"),
        )

        self.assertTrue(evaluation.is_final)
        self.assertIsNone(evaluation.progress)

    # EVA15
    def test_15_duplicate_final_evaluation_rejected(self):
        self.create_evaluation(
            is_final=True,
            progress=None,
        )

        duplicate = self.build_evaluation(
            is_final=True,
            progress=None,
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    # EVA16
    def test_16_multiple_normal_evaluations_allowed(self):
        self.create_evaluation(
            comment="First evaluation",
        )

        self.create_evaluation(
            comment="Second evaluation",
        )

        self.assertEqual(
            Evaluation.objects.filter(
                application=self.application,
                is_final=False,
            ).count(),
            2,
        )

    # EVA17
    def test_17_final_evaluation_with_progress_rejected(self):
        progress = self.create_progress()

        evaluation = self.build_evaluation(
            is_final=True,
            progress=progress,
        )

        with self.assertRaises(ValidationError):
            evaluation.full_clean()

    # EVA18
    def test_18_progress_with_evaluation_is_protected(self):
        progress = self.create_progress()

        self.create_evaluation(
            progress=progress,
        )

        with self.assertRaises(ProtectedError):
            progress.delete()

    # EVA19
    def test_19_application_with_evaluation_is_protected(self):
        self.create_evaluation(
            progress=None,
        )

        with self.assertRaises(ProtectedError):
            self.application.delete()

    # EVA20
    def test_20_evaluation_reviewer_is_protected(self):
        evaluation = self.create_evaluation()

        with self.assertRaises(ProtectedError) as context:
            self.employer_user.delete()

        self.assertIn(
            evaluation,
            context.exception.protected_objects,
        )