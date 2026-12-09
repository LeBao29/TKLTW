
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from apps.applications.models import (
    ApplicationHistory,
    ApplicationStatus,
)
from apps.applications.test_helpers import (
    create_shared_test_data,
    create_test_application,
)
from apps.notifications.models import Notification, NotificationType

from .models import Progress, Evaluation
from .services import (
    get_learning_application,
    get_progress_entries,
    get_evaluations,
    create_progress,
    create_evaluation,
    complete_learning,
)


S = ApplicationStatus


# ============================================================
# SHARED TEST DATA
# ============================================================

class LearningWorkflowBase(TestCase):

    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()

        cls.student = data["student1"]
        cls.other_student = data["student2"]

        cls.company = data["company1"]
        cls.other_company = data["company2"]

        cls.student_user = cls.student.user
        cls.other_student_user = cls.other_student.user

        cls.employer_user = cls.company.user
        cls.other_employer_user = cls.other_company.user

        cls.admin = data["admin"]

        cls.application = data["application1"]
        cls.application.status = S.IN_PROGRESS
        cls.application.save(update_fields=["status"])

        cls.other_application = create_test_application(
            student=cls.other_student,
            opportunity=data["opportunity2"],
            status=S.IN_PROGRESS,
        )

    def add_progress(self, **kwargs):
        data = {
            "actor": self.student_user,
            "application_id": self.application.pk,
            "content": "Hoan thanh nhiem vu duoc giao.",
            "progress_percent": 50,
            "report_date": timezone.localdate(),
        }
        data.update(kwargs)
        return create_progress(**data)

    def add_evaluation(self, **kwargs):
        data = {
            "actor": self.employer_user,
            "application_id": self.application.pk,
            "comment": "Sinh vien hoan thanh tot nhiem vu.",
            "score": Decimal("85.00"),
        }
        data.update(kwargs)
        return create_evaluation(**data)

    def finish_learning(self, **kwargs):
        data = {
            "actor": self.employer_user,
            "application_id": self.application.pk,
            "comment": "Hoan thanh qua trinh hoc viec.",
            "score": Decimal("90.00"),
        }
        data.update(kwargs)
        return complete_learning(**data)

    def set_status(self, status):
        self.application.status = status
        self.application.save(update_fields=["status"])


# ============================================================
# GROUP A: SERVICE TESTS
# ============================================================

class ProgressServiceTests(LearningWorkflowBase):

    def test_01_student_can_view_learning_application(self):
        result = get_learning_application(
            user=self.student_user,
            application_id=self.application.pk,
        )
        self.assertEqual(result.pk, self.application.pk)

    def test_02_employer_can_view_learning_application(self):
        result = get_learning_application(
            user=self.employer_user,
            application_id=self.application.pk,
        )
        self.assertEqual(result.pk, self.application.pk)

    def test_03_other_student_cannot_view_application(self):
        with self.assertRaises(
            (PermissionDenied, self.application.DoesNotExist)
        ):
            get_learning_application(
                user=self.other_student_user,
                application_id=self.application.pk,
            )

    def test_04_other_employer_cannot_view_application(self):
        with self.assertRaises(
            (PermissionDenied, self.application.DoesNotExist)
        ):
            get_learning_application(
                user=self.other_employer_user,
                application_id=self.application.pk,
            )

    def test_05_admin_cannot_view_learning_application(self):
        with self.assertRaises(PermissionDenied):
            get_learning_application(
                user=self.admin,
                application_id=self.application.pk,
            )

    def test_06_application_not_started(self):
        self.set_status(S.SUBMITTED)

        with self.assertRaises(
            (PermissionDenied, ValidationError)
        ):
            get_learning_application(
                user=self.student_user,
                application_id=self.application.pk,
            )

    def test_07_create_progress_success(self):
        progress = self.add_progress()

        self.assertEqual(
            progress.application_id,
            self.application.pk,
        )
        self.assertEqual(progress.progress_percent, 50)
        self.assertEqual(Progress.objects.count(), 1)

    def test_08_progress_creates_notification(self):
        self.add_progress()

        notification = Notification.objects.get(
            recipient=self.employer_user,
            type=NotificationType.PROGRESS,
        )

        self.assertEqual(
            notification.target_url,
            reverse(
                "progress:detail",
                kwargs={"application_id": self.application.pk},
            ),
        )

    def test_09_progress_zero_is_valid(self):
        progress = self.add_progress(progress_percent=0)
        self.assertEqual(progress.progress_percent, 0)

    def test_10_progress_one_hundred_is_valid(self):
        progress = self.add_progress(progress_percent=100)
        self.assertEqual(progress.progress_percent, 100)

        self.application.refresh_from_db()
        self.assertEqual(
            self.application.status,
            S.IN_PROGRESS,
        )

    def test_11_negative_progress_is_invalid(self):
        with self.assertRaises(ValidationError):
            self.add_progress(progress_percent=-1)

    def test_12_progress_above_one_hundred_is_invalid(self):
        with self.assertRaises(ValidationError):
            self.add_progress(progress_percent=101)

    def test_13_blank_progress_is_invalid(self):
        with self.assertRaises(ValidationError):
            self.add_progress(content="   ")

    def test_14_future_report_date_is_invalid(self):
        with self.assertRaises(ValidationError):
            self.add_progress(
                report_date=(
                    timezone.localdate()
                    + timedelta(days=1)
                )
            )

    def test_15_employer_cannot_create_progress(self):
        with self.assertRaises(PermissionDenied):
            self.add_progress(actor=self.employer_user)

    def test_16_other_student_cannot_create_progress(self):
        with self.assertRaises(
            (PermissionDenied, self.application.DoesNotExist)
        ):
            self.add_progress(actor=self.other_student_user)

    def test_17_progress_after_completion_is_invalid(self):
        self.set_status(S.COMPLETED)

        with self.assertRaises(
            (PermissionDenied, ValidationError)
        ):
            self.add_progress()

    def test_18_progress_list_is_scoped(self):
        own = self.add_progress()

        self.add_progress(
            actor=self.other_student_user,
            application_id=self.other_application.pk,
        )

        result = get_progress_entries(
            user=self.student_user,
            application_id=self.application.pk,
        )

        self.assertEqual(
            list(result.values_list("pk", flat=True)),
            [own.pk],
        )

    def test_19_create_general_evaluation(self):
        evaluation = self.add_evaluation()

        self.assertEqual(
            evaluation.reviewer_id,
            self.employer_user.pk,
        )
        self.assertEqual(
            evaluation.score,
            Decimal("85.00"),
        )
        self.assertFalse(evaluation.is_final)
        self.assertIsNone(evaluation.progress_id)

    def test_20_evaluation_with_progress(self):
        progress = self.add_progress()

        evaluation = self.add_evaluation(
            progress_id=progress.pk,
        )

        self.assertEqual(
            evaluation.progress_id,
            progress.pk,
        )

    def test_21_evaluation_creates_notification(self):
        self.add_evaluation()

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student_user,
                type=NotificationType.EVALUATION,
            ).exists()
        )

    def test_22_evaluation_without_score(self):
        evaluation = self.add_evaluation(score=None)
        self.assertIsNone(evaluation.score)

    def test_23_invalid_evaluation_score(self):
        for score in [
            Decimal("-1"),
            Decimal("101"),
        ]:
            with self.subTest(score=score):
                with self.assertRaises(ValidationError):
                    self.add_evaluation(score=score)

    def test_24_blank_evaluation_is_invalid(self):
        with self.assertRaises(ValidationError):
            self.add_evaluation(comment="   ")

    def test_25_student_cannot_evaluate(self):
        with self.assertRaises(PermissionDenied):
            self.add_evaluation(actor=self.student_user)

    def test_26_other_employer_cannot_evaluate(self):
        with self.assertRaises(
            (PermissionDenied, self.application.DoesNotExist)
        ):
            self.add_evaluation(
                actor=self.other_employer_user,
            )

    def test_27_cannot_evaluate_other_application_progress(self):
        progress = self.add_progress(
            actor=self.other_student_user,
            application_id=self.other_application.pk,
        )

        with self.assertRaises(ValidationError):
            self.add_evaluation(
                progress_id=progress.pk,
            )

    def test_28_student_can_read_evaluations(self):
        evaluation = self.add_evaluation()

        result = get_evaluations(
            user=self.student_user,
            application_id=self.application.pk,
        )

        self.assertIn(evaluation, result)

    def test_29_complete_learning_success(self):
        evaluation = self.finish_learning()

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            S.COMPLETED,
        )
        self.assertTrue(evaluation.is_final)
        self.assertIsNone(evaluation.progress_id)

    def test_30_completion_creates_history(self):
        self.finish_learning()

        self.assertTrue(
            ApplicationHistory.objects.filter(
                application=self.application,
                from_status=S.IN_PROGRESS,
                to_status=S.COMPLETED,
                actor=self.employer_user,
            ).exists()
        )

    def test_31_completion_creates_notification(self):
        self.finish_learning()

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student_user,
                type=NotificationType.EVALUATION,
            ).exists()
        )

    def test_32_student_cannot_complete_learning(self):
        with self.assertRaises(PermissionDenied):
            self.finish_learning(
                actor=self.student_user,
            )

    def test_33_cannot_complete_twice(self):
        self.finish_learning()

        with self.assertRaises(
            (PermissionDenied, ValidationError)
        ):
            self.finish_learning()

        self.assertEqual(
            Evaluation.objects.filter(
                application=self.application,
                is_final=True,
            ).count(),
            1,
        )

    def test_34_cannot_evaluate_after_completion(self):
        self.finish_learning()

        with self.assertRaises(
            (PermissionDenied, ValidationError)
        ):
            self.add_evaluation()

    def test_35_completed_learning_remains_readable(self):
        progress = self.add_progress()
        evaluation = self.finish_learning()

        result = get_progress_entries(
            user=self.student_user,
            application_id=self.application.pk,
        )
        self.assertIn(progress, result)

        result = get_evaluations(
            user=self.student_user,
            application_id=self.application.pk,
        )
        self.assertIn(evaluation, result)

    def test_36_progress_transaction_rollback(self):
        with patch(
            "apps.progress.services.create_notification",
            side_effect=RuntimeError("Notification error"),
        ):
            with self.assertRaises(RuntimeError):
                self.add_progress()

        self.assertFalse(
            Progress.objects.filter(
                application=self.application,
            ).exists()
        )

    def test_37_evaluation_transaction_rollback(self):
        with patch(
            "apps.progress.services.create_notification",
            side_effect=RuntimeError("Notification error"),
        ):
            with self.assertRaises(RuntimeError):
                self.add_evaluation()

        self.assertFalse(
            Evaluation.objects.filter(
                application=self.application,
            ).exists()
        )

    def test_38_completion_transaction_rollback(self):
        with patch(
            "apps.progress.services.create_notification",
            side_effect=RuntimeError("Notification error"),
        ):
            with self.assertRaises(RuntimeError):
                self.finish_learning()

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            S.IN_PROGRESS,
        )

        self.assertFalse(
            Evaluation.objects.filter(
                application=self.application,
                is_final=True,
            ).exists()
        )

        self.assertFalse(
            ApplicationHistory.objects.filter(
                application=self.application,
                to_status=S.COMPLETED,
            ).exists()
        )


# ============================================================
# GROUP B: VIEW TESTS
# ============================================================

class ProgressViewTests(LearningWorkflowBase):

    def url(self, name):
        return reverse(
            f"progress:{name}",
            kwargs={
                "application_id": self.application.pk,
            },
        )

    def progress_data(self):
        return {
            "report_date": (
                timezone.localdate().isoformat()
            ),
            "content": "Noi dung nhat ky kiem thu.",
            "progress_percent": 60,
        }

    def evaluation_data(self):
        return {
            "progress": "",
            "comment": "Nhan xet kiem thu.",
            "score": "85.00",
        }

    def completion_data(self):
        return {
            "comment": "Hoan thanh hoc viec.",
            "score": "90.00",
            "confirm": "on",
        }

    def test_01_anonymous_redirected(self):
        response = self.client.get(self.url("detail"))
        self.assertEqual(response.status_code, 302)

    def test_02_student_detail_page(self):
        self.client.force_login(self.student_user)

        response = self.client.get(self.url("detail"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "progress/detail.html",
        )
        self.assertTrue(
            response.context["can_add_progress"]
        )
        self.assertFalse(
            response.context["can_evaluate"]
        )

    def test_03_employer_detail_page(self):
        self.client.force_login(self.employer_user)

        response = self.client.get(self.url("detail"))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            response.context["can_add_progress"]
        )
        self.assertTrue(
            response.context["can_evaluate"]
        )

    def test_04_other_student_denied(self):
        self.client.force_login(
            self.other_student_user
        )

        response = self.client.get(self.url("detail"))

        self.assertEqual(response.status_code, 404)

    def test_05_other_employer_denied(self):
        self.client.force_login(
            self.other_employer_user
        )

        response = self.client.get(self.url("detail"))

        self.assertEqual(response.status_code, 404)

    def test_06_admin_denied(self):
        self.client.force_login(self.admin)

        response = self.client.get(self.url("detail"))

        self.assertEqual(response.status_code, 403)

    def test_07_create_progress_post(self):
        self.client.force_login(self.student_user)

        response = self.client.post(
            self.url("create"),
            self.progress_data(),
        )

        self.assertRedirects(
            response,
            self.url("detail"),
        )

        self.assertTrue(
            Progress.objects.filter(
                application=self.application,
                progress_percent=60,
            ).exists()
        )

    def test_08_invalid_progress_form(self):
        self.client.force_login(self.student_user)

        data = self.progress_data()
        data["progress_percent"] = 101

        response = self.client.post(
            self.url("create"),
            data,
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "progress_percent",
            response.context["progress_form"].errors,
        )

        self.assertFalse(
            Progress.objects.filter(
                application=self.application,
            ).exists()
        )

    def test_09_employer_cannot_post_progress(self):
        self.client.force_login(self.employer_user)

        response = self.client.post(
            self.url("create"),
            self.progress_data(),
        )

        self.assertEqual(response.status_code, 403)

    def test_10_evaluation_post(self):
        self.client.force_login(self.employer_user)

        response = self.client.post(
            self.url("evaluate"),
            self.evaluation_data(),
        )

        self.assertRedirects(
            response,
            self.url("detail"),
        )

        self.assertTrue(
            Evaluation.objects.filter(
                application=self.application,
                is_final=False,
            ).exists()
        )

    def test_11_student_cannot_post_evaluation(self):
        self.client.force_login(self.student_user)

        response = self.client.post(
            self.url("evaluate"),
            self.evaluation_data(),
        )

        self.assertEqual(response.status_code, 403)

    def test_12_forged_progress_id_is_invalid(self):
        progress = self.add_progress(
            actor=self.other_student_user,
            application_id=self.other_application.pk,
        )

        self.client.force_login(self.employer_user)

        data = self.evaluation_data()
        data["progress"] = progress.pk

        response = self.client.post(
            self.url("evaluate"),
            data,
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "progress",
            response.context["evaluation_form"].errors,
        )

        self.assertFalse(
            Evaluation.objects.filter(
                application=self.application,
            ).exists()
        )

    def test_13_completion_post(self):
        self.client.force_login(self.employer_user)

        response = self.client.post(
            self.url("complete"),
            self.completion_data(),
        )

        self.assertRedirects(
            response,
            self.url("detail"),
        )

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            S.COMPLETED,
        )

    def test_14_completion_requires_confirmation(self):
        self.client.force_login(self.employer_user)

        data = self.completion_data()
        data.pop("confirm")

        response = self.client.post(
            self.url("complete"),
            data,
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "confirm",
            response.context["completion_form"].errors,
        )

        self.application.refresh_from_db()

        self.assertEqual(
            self.application.status,
            S.IN_PROGRESS,
        )

    def test_15_student_cannot_complete(self):
        self.client.force_login(self.student_user)

        response = self.client.post(
            self.url("complete"),
            self.completion_data(),
        )

        self.assertEqual(response.status_code, 403)

    def test_16_write_endpoints_require_post(self):
        cases = [
            ("create", self.student_user),
            ("evaluate", self.employer_user),
            ("complete", self.employer_user),
        ]

        for name, user in cases:
            with self.subTest(name=name):
                self.client.force_login(user)

                response = self.client.get(
                    self.url(name)
                )

                self.assertEqual(
                    response.status_code,
                    405,
                )

    def test_17_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)

        client.force_login(self.student_user)

        response = client.post(
            self.url("create"),
            self.progress_data(),
        )

        self.assertEqual(response.status_code, 403)

    def test_18_completed_page_is_read_only(self):
        self.add_progress()
        self.finish_learning()

        for user in [
            self.student_user,
            self.employer_user,
        ]:
            with self.subTest(user=user):
                self.client.force_login(user)

                response = self.client.get(
                    self.url("detail")
                )

                self.assertEqual(
                    response.status_code,
                    200,
                )

                self.assertFalse(
                    response.context["can_add_progress"]
                )

                self.assertFalse(
                    response.context["can_evaluate"]
                )

                self.assertIsNotNone(
                    response.context["final_evaluation"]
                )

    def test_19_progress_content_is_escaped(self):
        self.add_progress(
            content="<script>alert(1)</script>",
        )

        self.client.force_login(self.student_user)

        response = self.client.get(self.url("detail"))

        self.assertNotContains(
            response,
            "<script>alert(1)</script>",
        )

        self.assertContains(
            response,
            "&lt;script&gt;alert(1)&lt;/script&gt;",
        )

    def test_20_completed_application_rejects_new_progress(self):
        self.finish_learning()

        self.client.force_login(self.student_user)

        response = self.client.post(
            self.url("create"),
            self.progress_data(),
        )

        self.assertIn(
            response.status_code,
            [200, 400, 403],
        )

        self.assertFalse(
            Progress.objects.filter(
                application=self.application,
            ).exists()
        )
