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
