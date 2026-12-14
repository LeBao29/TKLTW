from django.test import TestCase
from django.urls import reverse
from datetime import date
from apps.applications.test_helpers import create_shared_test_data
from apps.applications.models import Application
from apps.schedules.models import WorkSchedule

class ApplicationEntryTests(TestCase):
    def test_search_allows_application_without_matching_data(self):
        data = create_shared_test_data()
        student, job = data["student2"], data["opportunity1"]
        self.client.force_login(student.user)
        response = self.client.get(reverse("search:opportunity_search"), {"selected": job.pk})
        self.assertContains(response, "Doanh nghiệp chưa cung cấp lịch tiếp nhận cho cơ hội này.")
        url = reverse("applications:submit", args=[job.pk])
        self.assertContains(response, url)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"cover_note": "Xin học việc"}).status_code, 302)
        application = Application.objects.get(student=student, opportunity=job)
        response = self.client.get(reverse("search:opportunity_search"), {"selected": job.pk})
        self.assertContains(response, reverse("applications:detail", args=[application.pk]))

    def test_search_displays_selected_opportunity_schedule_in_order(self):
        data = create_shared_test_data()
        job = data["opportunity1"]
        WorkSchedule.objects.create(
            opportunity=job,
            weekday=2,
            start_time=0,
            end_time=60,
            valid_from=date(2025, 2, 1),
            valid_to=date(2025, 2, 28),
        )
        WorkSchedule.objects.create(
            opportunity=job,
            weekday=0,
            start_time=1320,
            end_time=1440,
            valid_from=date(2025, 1, 1),
            valid_to=date(2025, 1, 31),
        )
        WorkSchedule.objects.create(
            opportunity=job,
            weekday=0,
            start_time=480,
            end_time=600,
            valid_from=date(2025, 3, 1),
            valid_to=date(2025, 3, 31),
        )
        WorkSchedule.objects.create(
            opportunity=data["opportunity2"],
            weekday=1,
            start_time=540,
            end_time=600,
            valid_from=date(2025, 4, 1),
            valid_to=date(2025, 4, 30),
        )

        response = self.client.get(
            reverse("search:opportunity_search"),
            {"selected": job.pk},
        )

        self.assertEqual(len(response.context["work_schedules"]), 3)
        self.assertContains(response, "Lịch tiếp nhận")
        self.assertContains(response, "Thứ Hai")
        self.assertContains(response, "08:00 – 10:00")
        self.assertContains(response, "22:00 – 24:00")
        self.assertContains(response, "Thứ Tư")
        self.assertContains(response, "01/02/2025 – 28/02/2025")
        self.assertLess(
            response.content.index(b"08:00"),
            response.content.index(b"22:00"),
        )
        self.assertLess(
            response.content.index(b"22:00"),
            response.content.index("Thứ Tư".encode("utf-8")),
        )
