from datetime import timedelta
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.applications.test_helpers import create_shared_test_data, create_test_application, create_test_opportunity
from apps.companies.models import CompanyStaffGrant
from apps.mediafiles.models import StoredFile
from apps.notifications.models import Notification
from .models import LearningTask, LearningPlan, TaskSubmission, WeeklyEvaluation, GuidanceSession, Progress


class LearningWorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.d = create_shared_test_data()
        cls.app = cls.d["application1"]
        cls.student = cls.app.student.user
        cls.owner = cls.d["company1"].user
        cls.mentor = User.objects.create_user(email="learning-mentor@example.org", role="EMPLOYER", status="ACTIVE")
        cls.grant = CompanyStaffGrant.objects.create(company=cls.d["company1"], role="MENTOR", user=cls.mentor, active=True)
        cls.app.mentor = cls.grant
        cls.app.status = "IN_PROGRESS"
        cls.app.save()
        cls.url = reverse("progress:workspace", args=[cls.app.pk])

    def post(self, actor, action, status=302, **values):
        self.client.force_login(actor)
        result = self.client.post(self.url, dict(action=action, **values))
        self.assertEqual(result.status_code, status)
        return result

    def task(self):
        self.post(self.mentor, "task", title="API", description="Viết API", priority="HIGH",
                  due_date=timezone.localdate()+timedelta(days=3))
        return LearningTask.objects.get(application=self.app)

    def test_full_learning_flow(self):
        self.post(self.mentor, "plan", goals="Python", milestones="Tuần 1", expected_result="API")
        self.assertTrue(LearningPlan.objects.filter(application=self.app).exists())
        task = self.task()
        self.assertContains(self.client.get(self.url), "Viết API")
        self.post(self.student, "start-task", task=task.pk)
        self.post(self.student, "submit", task=task.pk, link="https://example.org/result", notes="Lần 1")
        item = task.submissions.get()
        self.post(self.mentor, "review", task=task.pk, submission=item.pk, decision="REVISION", feedback="Sửa API")
        task.refresh_from_db()
        self.assertEqual(task.status, "REVISION")
        self.post(self.student, "submit", task=task.pk, attachment=SimpleUploadedFile("report.pdf", b"%PDF-1.4\n%%EOF"))
        item2 = task.submissions.first()
        self.assertEqual(task.submissions.count(), 2)
        self.assertTrue(StoredFile.objects.filter(pk=item2.file_key).exists())
        url = reverse("progress:learning-file", args=[self.app.pk, item2.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.post(self.mentor, "review", task=task.pk, submission=item2.pk, decision="DONE", feedback="Tốt")
        task.refresh_from_db()
        self.assertEqual(task.status, "DONE")
        self.post(self.mentor, "week", week=1, attitude=8, quality=10, skills=6, progress=8, communication=10,
                  comment="Tốt", improvement="Kiểm thử")
        self.assertEqual(WeeklyEvaluation.objects.get(application=self.app).score, 84)
        self.post(self.mentor, "week", week=1, attitude=10, quality=10, skills=10, progress=10, communication=10,
                  comment="Tốt", improvement="Không")
        self.assertEqual(WeeklyEvaluation.objects.get(application=self.app).score, 100)
        self.post(self.mentor, "guidance", topic="Hướng dẫn API", location="Phòng A",
                  starts_at=(timezone.localtime()+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"))
        self.assertTrue(GuidanceSession.objects.filter(application=self.app).exists())
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url), "Hướng dẫn API")
        self.assertContains(self.client.get(self.url), "Lần 1")
        self.post(self.mentor, "complete", comment="Đạt", score=95, confirm="on")
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "COMPLETED")
        self.assertTrue(Notification.objects.filter(recipient=self.student, target_url=self.url).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.mentor, target_url=self.url).exists())
        self.assertContains(self.client.get(self.url), "Cuối kỳ")
        self.post(self.mentor, "task", status=403, title="Không thể")

    def test_permission_revocation_and_invalid_upload(self):
        task = self.task()
        self.post(self.student, "task", status=403, title="Không")
        self.post(self.owner, "task", status=403, title="Không")
        self.client.force_login(self.d["student2"].user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.d["company2"].user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.post(self.student, "submit", task=task.pk, attachment=SimpleUploadedFile("bad.pdf", b"invalid"))
        self.assertFalse(TaskSubmission.objects.filter(task=task).exists())
        self.post(self.mentor, "complete", comment="Đạt", score=95, confirm="on")
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, "IN_PROGRESS")
        self.grant.active = False
        self.grant.save()
        self.client.force_login(self.mentor)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.post(self.mentor, "task", status=404, title="Không thể")

    def test_student_learning_menu_and_current_progress(self):
        url = reverse("progress:student-list")
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("students:dashboard")), f'href="{url}"')
        self.assertContains(self.client.get(reverse("applications:student-list")), f'href="{self.url}"')
        for state in ("DONE", "PENDING", "CANCELLED"):
            LearningTask.objects.create(application=self.app, title=state, description="API",
                                        due_date=timezone.localdate(), status=state)
        for days, percent in ((1, 20), (0, 60)):
            Progress.objects.create(application=self.app, report_date=timezone.localdate()-timedelta(days=days),
                                    progress_percent=percent, content="Nhật ký")
        page = self.client.get(url)
        self.assertContains(page, self.app.opportunity.title)
        self.assertContains(page, 'aria-valuenow="60"')
        self.assertContains(page, "1/2")
        self.assertContains(page, f'href="{self.url}"')
        self.assertContains(page, f'href="{reverse("progress:detail", args=[self.app.pk])}"')
        self.assertContains(self.client.get(self.url), "Nhật ký học việc")

    def test_learning_list_statuses_and_private_data(self):
        self.client.force_login(self.student)
        own = [self.app]
        for i, status in enumerate(("ACCEPTED", "COMPLETED", "CANCELLED", "SUBMITTED", "REJECTED"), 10):
            job = create_test_opportunity(self.d["company1"], index=i)
            app = create_test_application(self.app.student, job, status=status)
            if status in ("ACCEPTED", "COMPLETED", "CANCELLED"):
                own.append(app)
        foreign = create_test_application(self.d["student2"], self.d["opportunity2"], status="IN_PROGRESS")
        url = reverse("progress:student-list")
        page = self.client.get(url)
        self.assertEqual({a.pk for a in page.context["applications"]}, {a.pk for a in own})
        self.assertEqual(list(page.context["applications"])[0], self.app)
        for app in own:
            self.assertContains(page, f'href="{reverse("progress:workspace", args=[app.pk])}"')
        self.assertNotContains(page, foreign.opportunity.title)
        self.assertEqual(self.client.get(reverse("progress:workspace", args=[foreign.pk])).status_code, 404)
        self.assertNotContains(page, f'href="{reverse("progress:detail", args=[own[1].pk])}"')

    def test_learning_list_empty_state_and_roles(self):
        self.client.force_login(self.d["student2"].user)
        url = reverse("progress:student-list")
        self.assertContains(self.client.get(url), "Bạn chưa có kỳ học việc")
        self.assertEqual(self.client.post(url).status_code, 405)
        for user in (self.owner, self.mentor, self.d["admin"]):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
