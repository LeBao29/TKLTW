from django.test import TestCase
from django.urls import reverse
from apps.applications.test_helpers import create_shared_test_data
from apps.applications.models import Application

class ApplicationEntryTests(TestCase):
    def test_search_allows_application_without_matching_data(self):
        data = create_shared_test_data()
        student, job = data["student2"], data["opportunity1"]
        self.client.force_login(student.user)
        response = self.client.get(reverse("search:opportunity_search"), {"selected": job.pk})
        url = reverse("applications:submit", args=[job.pk])
        self.assertContains(response, url)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"cover_note": "Xin học việc"}).status_code, 302)
        application = Application.objects.get(student=student, opportunity=job)
        response = self.client.get(reverse("search:opportunity_search"), {"selected": job.pk})
        self.assertContains(response, reverse("applications:detail", args=[application.pk]))

    def test_withdrawn_application_can_be_resubmitted_from_old_detail_and_search(self):
        data = create_shared_test_data()
        student, job, old = data["student1"], data["opportunity1"], data["application1"]
        self.client.force_login(student.user)
        submit_url = reverse("applications:submit", args=[job.pk])
        old_detail = reverse("applications:detail", args=[old.pk])
        search_url = reverse("search:opportunity_search")
        response = self.client.post(reverse("applications:withdraw", args=[old.pk]), {"reason": "Đổi CV"})
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(old_detail), "Ứng tuyển lại")
        response = self.client.get(search_url, {"selected": job.pk})
        self.assertContains(response, "Ứng tuyển lại")
        self.assertContains(response, submit_url)
        self.assertEqual(self.client.post(submit_url, {"cover_note": "Lần 2"}).status_code, 302)
        current = Application.objects.get(student=student, opportunity=job, status="SUBMITTED")
        self.assertNotEqual(current.pk, old.pk)
        old.refresh_from_db()
        self.assertEqual(old.status, "WITHDRAWN")
        response = self.client.get(search_url, {"selected": job.pk})
        self.assertEqual(response.context["existing_application_id"], current.pk)
        self.assertNotContains(response, "Ứng tuyển lại")
        self.assertContains(self.client.get(old_detail), reverse("applications:detail", args=[current.pk]))
        response = self.client.post(submit_url, {"cover_note": "Đơn trùng"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(Application.objects.filter(student=student, opportunity=job).count(), 2)
