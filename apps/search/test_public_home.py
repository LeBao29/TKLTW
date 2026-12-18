from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch


@override_settings(ROOT_URLCONF="config.application_urls")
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
        self.assertContains(response, 'class="idn-brand" href="/"')
        self.assertNotContains(response, 'class="idn-brand" href="/opportunities/"')

    def test_public_pages_share_navigation(self):
        from django.contrib.auth import get_user_model
        pages = ("public-home", "search:opportunity_search", "companies:public-list")
        for role in (None, "STUDENT", "EMPLOYER", "ADMIN"):
            self.client.logout()
            if role:
                user = get_user_model().objects.create_user(
                    email=f"navbar-{role.lower()}@example.com", role=role, status="ACTIVE")
                self.client.force_login(user)
            for page in pages:
                with self.subTest(role=role, page=page):
                    response = self.client.get(reverse(page))
                    self.assertContains(response, 'class="idn-navbar"')
                    self.assertContains(response, "css/public-navbar.css")
                    header = response.content.decode(response.charset).split("</header>", 1)[0]
                    self.assertIn('class="idn-brand" href="/"', header)
                    self.assertIn(reverse("search:opportunity_search"), header)
                    self.assertIn(reverse("companies:public-list"), header)
                    self.assertIn(reverse("public-home") + "#gioi-thieu", header)
                    if role is None:
                        self.assertIn(reverse("accounts:login"), header)
                        self.assertNotIn(reverse("accounts:register-student"), header)
                        self.assertContains(response, reverse("accounts:register-student"))
                    else:
                        self.assertIn(f'action="{reverse("accounts:logout")}"', header)
                        self.assertIn('method="post"', header)
                        self.assertIn("Đăng xuất", header)
                    self.assertNotIn("Dashboard sinh viên", header)
                    self.assertNotIn("Dashboard doanh nghiệp", header)
                    if role == "STUDENT":
                        self.assertIn(reverse("students:profile"), header)
                        self.assertIn("Hồ sơ cá nhân", header)
                    elif role == "EMPLOYER":
                        self.assertIn(reverse("companies:profile-edit"), header)
                        self.assertIn("Hồ sơ doanh nghiệp", header)
                    elif role == "ADMIN":
                        self.assertIn(reverse("accounts:home"), header)
                    if page != "public-home":
                        self.assertIn('aria-current="page"', header)

    def test_shared_footer_and_about_navigation(self):
        home_url = reverse("public-home")
        for url in (home_url, reverse("search:opportunity_search")):
            response = self.client.get(url)
            self.assertContains(response, 'class="idn-mega-footer"')
            self.assertContains(response, 'href="' + home_url + '#gioi-thieu"')
            self.assertContains(response, "Dành cho sinh viên")
            self.assertContains(response, "Dành cho doanh nghiệp")
        self.assertContains(self.client.get(home_url), 'id="gioi-thieu"')

    def test_expanded_home_about_and_guest_navigation(self):
        from django.contrib.staticfiles import finders

        response = self.client.get(reverse("public-home"))
        self.assertContains(response, "Kết nối hôm nay.")
        self.assertContains(response, "Vững bước ngày mai.")
        self.assertContains(response, 'class="home-audience-card"', count=2)
        self.assertContains(response, 'class="home-journey-steps"')
        self.assertContains(response, "Sẵn sàng bắt đầu hành trình học việc?")
        self.assertContains(response, "images/home-about-team.webp")
        self.assertIsNotNone(finders.find("images/home-about-team.webp"))
        html = response.content.decode(response.charset)
        header = html.split("</header>", 1)[0]
        self.assertIn(reverse("accounts:login"), header)
        self.assertNotIn(reverse("accounts:register-student"), header)
        self.assertContains(response, reverse("accounts:register-student"))
        self.assertContains(response, reverse("accounts:register-employer"))
        self.assertContains(response, reverse("search:opportunity_search"))

    def test_auth_pages_share_brand_layout(self):
        for name in ("accounts:login", "accounts:register-student", "accounts:register-employer"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, 'class="auth-page"')
                self.assertContains(response, 'class="auth-card"')
                self.assertContains(response, 'class="idn-mega-footer"')

    def test_home_carousel_uses_real_public_jobs_and_limits_to_seven(self):
        from types import SimpleNamespace
        jobs = [SimpleNamespace(pk=i, title=f"Real job {i}", company=SimpleNamespace(name="Company"), location="Da Nang", description="Description", get_mode_display="Onsite", position=SimpleNamespace(name="Developer"), opportunityrequirement_set=SimpleNamespace(all=[])) for i in range(1, 9)]
        with patch("apps.search.views.public_jobs", return_value=jobs):
            response = self.client.get(reverse("public-home"))
        self.assertEqual(len(response.context["hero_jobs"]), 7)
        self.assertEqual(len(response.context["featured_jobs"]), 3)
        self.assertContains(response, "data-slide", count=7)
        self.assertContains(response, "?selected=7")
        self.assertNotContains(response, "Real job 8")
        self.assertNotContains(response, "96%")
