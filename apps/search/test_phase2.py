from datetime import timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.catalogs.models import Position
from apps.companies.models import CompanyProfile
from apps.opportunities.models import Opportunity


@override_settings(ROOT_URLCONF="config.schema_test_urls")
class PhaseTwoSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        user = get_user_model().objects.create_user(
            email="phase2-company@example.com", role="EMPLOYER", status="ACTIVE")
        cls.company = CompanyProfile.objects.create(
            user=user, name="Design Studio", tax_code="1234567999", field="IT",
            address="Đà Nẵng", contact_name="Contact", contact_email=user.email,
            status="VERIFIED", logo="companies/logos/example.png")
        cls.design = Position.objects.create(name="UI Designer", field="UX Design")
        cls.dev = Position.objects.create(name="Programmer", field="Engineering")
        common = dict(company=cls.company, description="Description", location="Đà Nẵng",
                      mode="HYBRID", slots=3, hours_per_week=40,
                      deadline=cls.today+timedelta(days=10), status="PUBLISHED",
                      conditions="Yêu cầu Figma", benefits="Có người hướng dẫn",
                      allowance=Decimal("1500000"), published_at=timezone.now())
        cls.job = Opportunity.objects.create(
            **common, position=cls.design, title="Design job",
            start_date=cls.today+timedelta(days=20), end_date=cls.today+timedelta(days=40))
        cls.other = Opportunity.objects.create(
            **common, position=cls.dev, title="Engineering job",
            start_date=cls.today+timedelta(days=50), end_date=cls.today+timedelta(days=70))
        cls.hidden = Opportunity.objects.create(
            **dict(common, status="PAUSED"), position=cls.design, title="Hidden job",
            start_date=cls.job.start_date, end_date=cls.job.end_date)
        cls.student_user = get_user_model().objects.create_user(
            email="phase2-student@example.com", role="STUDENT", status="ACTIVE")

    def test_catalog_and_combined_filters(self):
        response = self.client.get(reverse("search:opportunity_search"), {
            "field": "UX Design", "position": self.design.pk, "mode": "HYBRID",
            "location": "Đà Nẵng", "date_from": self.job.end_date.isoformat(),
            "date_to": self.job.end_date.isoformat()})
        self.assertEqual(response.context["total_results"], 1)
        self.assertEqual(response.context["selected_id"], self.job.pk)
        self.assertContains(response, "UX Design")
        self.assertContains(response, "Engineering")
        self.assertContains(response, "UI Designer")
        self.assertNotContains(response, "Hidden job")
        self.assertIn("date_from=", response.context["filter_query"])

    def test_invalid_and_nonoverlapping_date(self):
        url = reverse("search:opportunity_search")
        response = self.client.get(url, {"date_from": "bad"})
        self.assertContains(response, "Ngày không hợp lệ")
        self.assertEqual(response.context["total_results"], 0)
        response = self.client.get(url, {"date_to": self.today.isoformat()})
        self.assertEqual(response.context["total_results"], 0)

    def test_details_company_link_and_logo(self):
        response = self.client.get(reverse("search:opportunity_search"), {"selected": self.job.pk})
        self.assertContains(response, "Số lượng tuyển:")
        self.assertContains(response, "Yêu cầu Figma")
        self.assertContains(response, "Có người hướng dẫn")
        self.assertContains(response, "VNĐ")
        profile_url = reverse("companies:public-detail", args=[self.company.pk])
        self.assertContains(response, profile_url)
        self.assertContains(response, reverse("company-logo", args=[self.company.pk]))
        detail = self.client.get(profile_url)
        self.assertContains(detail, reverse("search:opportunity_search") + "?selected=" + str(self.job.pk))

    def test_search_card_highlight_and_selected_job(self):
        response = self.client.get(reverse("search:opportunity_search"), {
            "selected": self.job.pk, "location": "Đà Nẵng"})
        self.assertContains(response, "css/opportunity-cards.css")
        self.assertContains(response, 'class="opportunity-card selected"', count=1)
        self.assertContains(response, 'aria-current="true"', count=1)
        self.assertContains(response, "Đang xem")
        self.assertContains(response, "Xem chi tiết")
        self.assertContains(response, f"selected={self.other.pk}")
        self.assertEqual(response.context["selected_id"], self.job.pk)
        other = self.client.get(reverse("search:opportunity_search"), {"selected": self.other.pk})
        self.assertEqual(other.context["selected_id"], self.other.pk)

    def test_favorite_preserves_filters(self):
        self.client.force_login(self.student_user)
        response = self.client.post(reverse("search:favorite-update", args=[self.job.pk]), {
            "action": "add", "field": "UX Design", "position": self.design.pk,
            "date_from": self.job.start_date.isoformat(), "next": "https://example.com"})
        self.assertEqual(response.status_code, 302)
        parts = urlsplit(response["Location"])
        self.assertEqual(parts.path, reverse("search:opportunity_search"))
        self.assertEqual(parse_qs(parts.query), {
            "field": ["UX Design"], "position": [str(self.design.pk)],
            "date_from": [self.job.start_date.isoformat()], "selected": [str(self.job.pk)]})
