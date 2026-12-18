from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.interviews.models import Interview, InterviewStatus
from apps.moderation.opportunity_services import public_queryset, is_publicly_visible
from apps.notifications.models import Notification
from .models import ApplicationStatus as S, ApplicationHistory
from .services import change_application_status
from .test_helpers import create_shared_test_data, create_test_application


class DirectHiringTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()
        cls.application = data["application1"]
        cls.job = data["opportunity1"]
        cls.employer = data["company1"].user
        cls.other_employer = data["company2"].user
        cls.student = data["student1"].user
        cls.other_student = data["student2"]
        cls.job.slots = 1
        cls.job.save(update_fields=["slots"])

    def setUp(self):
        self.url = reverse("applications:update-status", args=[self.application.pk])
        self.client.force_login(self.employer)

    def test_hire_from_calendar_keeps_history_and_hides_event(self):
        self.application.status = S.INTERVIEW
        self.application.save(update_fields=["status"])
        start = timezone.now() - timedelta(minutes=10)
        event = Interview.objects.create(application=self.application, starts_at=start, mode="OFFLINE",
                                         location_or_link="Da Nang", status=InterviewStatus.CONFIRMED)
        calendar = reverse("interviews:employer-calendar")
        week = timezone.localdate(start).isoformat()
        self.assertContains(self.client.get(calendar, {"week": week}), "Nhận sinh viên")
        response = self.client.post(self.url, {"new_status": S.ACCEPTED, "return_to": "calendar", "week": week}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(day["events"] for day in response.context["days"]))
        self.assertFalse(response.context["upcoming"])
        self.application.refresh_from_db()
        event.refresh_from_db()
        self.assertEqual(self.application.status, S.ACCEPTED)
        self.assertEqual(event.status, InterviewStatus.COMPLETED)
        self.assertTrue(ApplicationHistory.objects.filter(application=self.application, to_status=S.ACCEPTED).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.student, title="Doanh nghiệp đã nhận bạn vào học việc").exists())
        self.assertContains(self.client.get(reverse("interviews:list", args=[self.application.pk])), "Đã hoàn thành")
        self.assertContains(self.client.get(reverse("applications:detail", args=[self.application.pk])), "Bắt đầu học việc")
        self.client.post(self.url, {"new_status": S.IN_PROGRESS})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, S.IN_PROGRESS)

    def test_capacity_public_visibility_and_reopen_after_withdrawal(self):
        candidate = create_test_application(self.other_student, self.job, S.OFFERED)
        self.assertTrue(is_publicly_visible(self.job))
        self.assertContains(self.client.get(reverse("applications:employer-list")), "Nhận sinh viên")
        self.client.post(self.url, {"new_status": S.ACCEPTED})
        self.assertFalse(is_publicly_visible(self.job))
        self.assertFalse(public_queryset().filter(pk=self.job.pk).exists())
        self.assertNotContains(self.client.get("/"), self.job.title)
        self.assertNotContains(self.client.get("/opportunities/", {"selected": self.job.pk}), self.job.title)
        self.assertContains(self.client.get(reverse("opportunities:detail", args=[self.job.pk])), self.job.title)
        with self.assertRaises(ValidationError):
            change_application_status(application_id=candidate.pk, actor=self.other_student.user, new_status=S.ACCEPTED)
        self.client.force_login(self.other_student.user)
        self.assertEqual(self.client.get(reverse("applications:submit", args=[self.job.pk])).status_code, 404)
        self.client.force_login(self.student)
        self.client.post(reverse("applications:withdraw", args=[self.application.pk]))
        self.assertTrue(public_queryset().filter(pk=self.job.pk).exists())

    def test_expiry_hides_public_not_existing_candidate(self):
        self.job.deadline = timezone.localdate() - timedelta(days=1)
        self.job.save(update_fields=["deadline"])
        self.assertFalse(public_queryset().filter(pk=self.job.pk).exists())
        self.assertNotContains(self.client.get("/"), self.job.title)
        self.assertNotContains(self.client.get("/opportunities/"), self.job.title)
        self.assertContains(self.client.get(reverse("applications:detail", args=[self.application.pk])), "Nhận sinh viên")
        self.client.post(self.url, {"new_status": S.ACCEPTED})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, S.ACCEPTED)

    def test_permissions_and_pending_interview(self):
        self.client.force_login(self.other_employer)
        self.assertEqual(self.client.post(self.url, {"new_status": S.ACCEPTED}).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.url, {"new_status": S.ACCEPTED}).status_code, 403)
        self.client.force_login(self.employer)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        event = Interview.objects.create(application=self.application, starts_at=timezone.now()+timedelta(days=2),
                                         mode="OFFLINE", location_or_link="Da Nang", status=InterviewStatus.PENDING)
        self.client.post(self.url, {"new_status": S.ACCEPTED})
        self.client.post(self.url, {"new_status": S.ACCEPTED})
        event.refresh_from_db()
        self.assertEqual(event.status, InterviewStatus.CANCELLED)
        self.assertEqual(ApplicationHistory.objects.filter(application=self.application, to_status=S.ACCEPTED).count(), 1)
