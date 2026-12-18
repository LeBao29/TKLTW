"""Regression tests for applicant entry points and the employer calendar."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.applications.models import ApplicationStatus, ApplicationHistory
from apps.applications.test_helpers import create_shared_test_data, create_test_application, create_test_opportunity
from apps.notifications.models import Notification, NotificationType
from .models import Interview, InterviewStatus
from .services import schedule_interview


class EmployerCalendarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.data = create_shared_test_data()
        cls.application = cls.data["application1"]
        cls.employer = cls.data["company1"].user
        cls.student = cls.data["student1"].user
        cls.other_employer = cls.data["company2"].user
        cls.other_student = cls.data["student2"].user
        cls.other_job = cls.data["opportunity2"]
        cls.second_job = create_test_opportunity(cls.data["company1"], index=3)
        cls.other_application = create_test_application(cls.data["student2"], cls.other_job)
        cls.second_application = create_test_application(cls.data["student2"], cls.second_job)

    def setUp(self):
        self.client.force_login(self.employer)
        self.start = timezone.localtime(timezone.now() + timedelta(days=9)).replace(hour=9, minute=0, second=0, microsecond=0)
        self.end = self.start + timedelta(hours=1)
        self.calendar = reverse("interviews:employer-calendar")
        self.schedule = reverse("interviews:schedule", args=[self.application.pk])

    def data_for_form(self):
        return {"starts_at": self.start.strftime("%Y-%m-%dT%H:%M"),
                "mode": "ONLINE", "location_or_link": "https://example.com/meeting"}

    def create_event(self, application, actor, **extra):
        fields = dict(actor=actor, application_id=application.pk, starts_at=self.start,
                      ends_at=self.end, mode="ONLINE", location_or_link="https://example.com/meeting")
        fields.update(extra)
        return schedule_interview(**fields)

    def test_entry_points_and_job_filter(self):
        job = self.application.opportunity
        listing = self.client.get(reverse("opportunities:list"))
        self.assertContains(listing, f"?job={job.pk}")
        detail = self.client.get(reverse("opportunities:detail", args=[job.pk]))
        self.assertContains(detail, "Ứng viên / Tạo lịch phỏng vấn")
        self.assertContains(detail, f'{reverse("applications:employer-list")}?job={job.pk}')
        candidates = self.client.get(reverse("applications:employer-list"), {"job": job.pk})
        self.assertContains(candidates, self.schedule)
        self.assertNotContains(candidates, reverse("interviews:schedule", args=[self.second_application.pk]))
        self.assertEqual(list(candidates.context["applications"]), [self.application])
        individual = self.client.get(reverse("applications:detail", args=[self.application.pk]))
        self.assertContains(individual, self.schedule)
        self.assertContains(individual, self.calendar)
        interviews = self.client.get(reverse("interviews:list", args=[self.application.pk]))
        self.assertContains(interviews, "Tạo lịch phỏng vấn")

    def test_submitted_application_creates_calendar_event_atomically(self):
        self.assertNotContains(self.client.get(self.schedule), 'name="ends_at"')
        response = self.client.post(self.schedule, self.data_for_form(), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.calendar, response.redirect_chain[0][0])
        self.assertContains(response, self.application.student.full_name)
        self.assertContains(response, self.application.opportunity.title)
        self.assertContains(response, "Chờ xác nhận")
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ApplicationStatus.INTERVIEW)
        self.assertEqual(list(ApplicationHistory.objects.filter(application=self.application).order_by("pk").values_list("to_status", flat=True))[-2:], ["REVIEWING", "INTERVIEW"])
        self.assertEqual(Interview.objects.filter(application=self.application).count(), 1)
        self.assertIsNone(Interview.objects.get(application=self.application).ends_at)
        self.assertTrue(Notification.objects.filter(recipient=self.student, type=NotificationType.INTERVIEW).exists())
        self.client.post(self.schedule, self.data_for_form())
        self.assertEqual(Interview.objects.filter(application=self.application).count(), 1)

    def test_calendar_owner_and_job_filter(self):
        event = self.create_event(self.application, self.employer)
        second = self.create_event(self.second_application, self.employer)
        other = self.create_event(self.other_application, self.other_employer)
        response = self.client.get(self.calendar, {"week": self.start.date().isoformat()})
        ids = {i.pk for day in response.context["days"] for i in day["events"]}
        self.assertEqual(ids, {event.pk, second.pk})
        self.assertNotIn(other.pk, ids)
        filtered = self.client.get(self.calendar, {"week": self.start.date(), "job": self.application.opportunity_id})
        self.assertEqual({i.pk for day in filtered.context["days"] for i in day["events"]}, {event.pk})
        for url in (self.calendar, reverse("applications:employer-list")):
            self.assertEqual(self.client.get(url, {"job": self.other_job.pk}).status_code, 404)
        self.client.force_login(self.other_employer)
        response = self.client.get(self.calendar, {"week": self.start.date()})
        self.assertEqual({i.pk for day in response.context["days"] for i in day["events"]}, {other.pk})

    def test_status_updates_appear_in_calendar_and_cancelled_not_upcoming(self):
        event = self.create_event(self.application, self.employer)
        status_url = reverse("interviews:update-status", args=[self.application.pk, event.pk])
        self.client.force_login(self.student)
        self.client.post(status_url, {"new_status": "CONFIRMED"})
        self.client.force_login(self.employer)
        response = self.client.get(self.calendar, {"week": self.start.date()})
        self.assertContains(response, "Đã xác nhận")
        self.client.post(status_url, {"new_status": "CANCELLED"})
        response = self.client.get(self.calendar, {"week": self.start.date()})
        self.assertContains(response, "Đã hủy")
        self.assertFalse(response.context["upcoming"])
        self.assertEqual(Interview.objects.get(pk=event.pk).status, InterviewStatus.CANCELLED)
        self.assertContains(self.client.get(reverse("interviews:list", args=[self.application.pk])), "Tạo lịch phỏng vấn")

    def test_declined_interview_disappears_but_history_and_notification_remain(self):
        event = self.create_event(self.application, self.employer)
        self.client.force_login(self.student)
        self.client.post(reverse("interviews:update-status", args=[self.application.pk, event.pk]),
                         {"new_status": "DECLINED"})
        self.client.force_login(self.employer)
        response = self.client.get(self.calendar, {"week": self.start.date()})
        self.assertNotIn(event.pk, {i.pk for day in response.context["days"] for i in day["events"]})
        self.assertFalse(response.context["upcoming"])
        self.assertEqual(Interview.objects.get(pk=event.pk).status, InterviewStatus.DECLINED)
        history = self.client.get(reverse("interviews:list", args=[self.application.pk]))
        self.assertContains(history, "Đã từ chối")
        data = self.client.get(reverse("notifications:unread-count")).json()
        self.assertEqual(data["latest_unread"]["title"], "Sinh viên đã từ chối lịch phỏng vấn")
        self.assertIn(self.application.student.full_name, data["latest_unread"]["body"])
        self.assertContains(self.client.get(reverse("public-home")), "data-notification-bell")
        self.assertContains(history, "Tạo lịch phỏng vấn")

    def test_employer_rejects_applicant_and_cancels_interview(self):
        event = self.create_event(self.application, self.employer)
        url = reverse("applications:update-status", args=[self.application.pk])
        self.assertContains(self.client.get(reverse("applications:detail", args=[self.application.pk])), "Từ chối ứng viên")
        self.client.force_login(self.other_employer)
        self.assertIn(self.client.post(url, {"new_status": "REJECTED"}).status_code, (403, 404))
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(url, {"new_status": "REJECTED"}).status_code, 403)
        self.client.force_login(self.employer)
        self.client.post(url, {"new_status": "REJECTED", "reason": "Chưa phù hợp"})
        self.application.refresh_from_db()
        event.refresh_from_db()
        self.assertEqual(self.application.status, ApplicationStatus.REJECTED)
        self.assertEqual(event.status, InterviewStatus.CANCELLED)
        self.assertTrue(ApplicationHistory.objects.filter(application=self.application, to_status=ApplicationStatus.REJECTED).exists())
        self.assertNotContains(self.client.get(self.calendar, {"week": self.start.date()}), self.application.student.full_name)
        self.client.force_login(self.student)
        data = self.client.get(reverse("notifications:unread-count")).json()
        self.assertEqual(data["latest_unread"]["title"], "Doanh nghiệp đã từ chối hồ sơ ứng tuyển")
        self.assertIn("Chưa phù hợp", data["latest_unread"]["body"])

    def test_employer_can_reject_new_submission_directly(self):
        path = reverse("applications:detail", args=[self.application.pk])
        self.assertContains(self.client.get(path), "Từ chối ứng viên")
        self.client.post(reverse("applications:update-status", args=[self.application.pk]), {"new_status": "REJECTED"})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ApplicationStatus.REJECTED)
        self.assertNotContains(self.client.get(path), "Từ chối ứng viên")

    def test_calendar_roles_and_methods(self):
        self.assertEqual(self.client.post(self.calendar).status_code, 405)
        for user in (self.student, self.data["admin"]):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.calendar).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.calendar).status_code, 302)

    def test_invalid_or_closed_application(self):
        self.application.status = ApplicationStatus.WITHDRAWN
        self.application.save(update_fields=["status"])
        self.assertNotContains(self.client.get(reverse("applications:detail", args=[self.application.pk])), self.schedule)
        response = self.client.post(self.schedule, self.data_for_form(), follow=True)
        self.assertContains(response, "Đơn chưa đủ điều kiện tạo lịch")
        self.assertFalse(Interview.objects.filter(application=self.application).exists())

    def test_invalid_week_falls_back_and_upcoming_visible(self):
        event = self.create_event(self.application, self.employer)
        response = self.client.get(self.calendar, {"week": "9999-12-31"})
        self.assertEqual(response.status_code, 200)
        self.assertIn(event, response.context["upcoming"])
        self.assertEqual(response.context["week_start"].weekday(), 0)
