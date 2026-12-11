from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch


@override_settings(ROOT_URLCONF="config.schema_test_urls")
class PublicHomeTests(TestCase):
    def test_home_empty_state_and_navigation(self):
        response = self.client.get(reverse("public-home"))
        self.assertContains(response, "Khởi đầu đúng hướng.")
        self.assertContains(response, "Hiện chưa có cơ hội học việc công khai")
        self.assertContains(response, reverse("search:opportunity_search"))
        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'name="location"')

    def test_selected_opportunity_on_later_page(self):
        rows = [dict(id=i, match_score=None) for i in range(1, 9)]
        with patch("apps.search.views.real_opportunities", return_value=rows):
            response = self.client.get(reverse("search:opportunity_search"), {"selected": "8"})
        self.assertEqual(response.context["selected_id"], 8)
        self.assertEqual(response.context["page_obj"].number, 2)

    def test_search_brand_returns_to_home(self):
        response = self.client.get(reverse("search:opportunity_search"))
        self.assertContains(response, 'class="brand" href="/"')
        self.assertNotContains(response, 'class="brand" href="/opportunities/"')

    def test_shared_footer_and_about_navigation(self):
        home_url = reverse("public-home")
        for url in (home_url, reverse("search:opportunity_search")):
            response = self.client.get(url)
            self.assertContains(response, 'class="idn-mega-footer"')
            self.assertContains(response, 'href="' + home_url + '#gioi-thieu"')
            self.assertContains(response, "Dành cho sinh viên")
            self.assertContains(response, "Dành cho doanh nghiệp")
        self.assertContains(self.client.get(home_url), 'id="gioi-thieu"')

    def test_auth_pages_share_brand_layout(self):
        for name in ("accounts:login", "accounts:register-student", "accounts:register-employer"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, 'class="auth-page"')
                self.assertContains(response, 'class="auth-card"')
                self.assertContains(response, 'class="idn-mega-footer"')
