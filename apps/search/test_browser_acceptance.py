from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest import skipIf

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.utils import timezone

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - optional developer dependency
    sync_playwright = None

from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.specialist_roles import SPECIALIST_GROUPS, seed_specialist_groups
from apps.applications.test_helpers import create_shared_test_data
from apps.companies.models import CompanyStaffGrant
from apps.notifications.models import Notification


@skipIf(sync_playwright is None, "optional Playwright dependency is not installed")
@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class BrowserAcceptanceTests(StaticLiveServerTestCase):
    """Exercise public navigation, role visibility and unread notifications."""

    def setUp(self):
        super().setUp()
        data = create_shared_test_data()
        student = data["student1"].user
        company = data["company1"]
        owner = company.user
        admin = data["admin"]

        roles = [("guest", None, None), ("student", student, "TestOnly@12345"), ("owner", owner, "TestOnly@12345")]
        for role in ("INTAKE", "RECRUITER", "INTERVIEWER", "MENTOR"):
            staff_user = User.objects.create_user(
                email=f"browser-{role.lower()}@example.com",
                password="BrowserTestOnly@12345",
                role=UserRole.EMPLOYER,
                status=UserStatus.ACTIVE,
                verified_at=timezone.now(),
            )
            CompanyStaffGrant.objects.create(
                company=company, user=staff_user, role=role, active=True
            )
            roles.append((role.lower(), staff_user, "BrowserTestOnly@12345"))
        roles.append(("superadmin", admin, "TestOnly@12345"))

        from django.contrib.auth.models import Group

        seed_specialist_groups()
        for index, (group_name, _permissions) in enumerate(SPECIALIST_GROUPS.items()):
            specialist = User.objects.create_user(
                email=f"browser-specialist-{index}@example.com",
                password="BrowserTestOnly@12345",
                role=UserRole.ADMIN,
                status=UserStatus.ACTIVE,
                is_staff=True,
                verified_at=timezone.now(),
            )
            specialist.groups.add(Group.objects.get(name=group_name))
            roles.append((f"specialist-{index}", specialist, "BrowserTestOnly@12345"))

        Notification.objects.create(
            recipient=student,
            type="SYSTEM",
            title="Browser acceptance unread notice",
            body="The unread notification indicator should be visible.",
        )
        self.roles = []
        for role_name, user, _password in roles:
            cookie_value = None
            if user is not None:
                self.client.force_login(user)
                cookie_value = self.client.cookies[settings.SESSION_COOKIE_NAME].value
            self.roles.append((role_name, user, cookie_value))

    def test_public_pages_and_fifteen_roles_on_desktop_and_mobile(self):
        # Keep Playwright's asyncio-backed sync loop off Django's ORM/test thread.
        with ThreadPoolExecutor(max_workers=1) as executor:
            failures = executor.submit(self._run_browser_checks).result()
        self.assertEqual(failures, [], "\n".join(failures))

    def _run_browser_checks(self):
        failures = []
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                return ["Playwright Chromium browser is not installed"]
            browser = playwright.chromium.launch(headless=True)
            try:
                for width, height in ((1366, 768), (390, 844)):
                    for role_name, user, cookie_value in self.roles:
                        context = browser.new_context(viewport={"width": width, "height": height})
                        page = context.new_page()
                        page_errors = []
                        bad_responses = []
                        page.on("pageerror", lambda error: page_errors.append(str(error)))
                        page.on(
                            "console",
                            lambda message: page_errors.append(message.text)
                            if message.type == "error" else None,
                        )
                        page.on(
                            "response",
                            lambda response: bad_responses.append((response.status, response.url))
                            if response.status in (404, 405, 500, 502, 503, 504) else None,
                        )
                        try:
                            if cookie_value:
                                context.add_cookies([{
                                    "name": settings.SESSION_COOKIE_NAME,
                                    "value": cookie_value,
                                    "url": self.live_server_url,
                                }])
                            response = page.goto(self.live_server_url + "/", wait_until="networkidle")
                            if response is None or response.status != 200:
                                failures.append(f"{width}x{height} {role_name}: home status {getattr(response, 'status', None)}")
                            if not page.locator(".idn-navbar").is_visible():
                                failures.append(f"{width}x{height} {role_name}: navbar is not visible")
                            if page.locator('a[href="/opportunities/"]').count() == 0:
                                failures.append(f"{width}x{height} {role_name}: search navigation is missing")
                            if user is None:
                                if page.locator("[data-notification-bell]").count() != 0:
                                    failures.append(f"{width}x{height} guest: notification bell leaked")
                            elif page.locator("[data-notification-bell]").count() != 1:
                                failures.append(f"{width}x{height} {role_name}: notification bell is missing")
                            if role_name == "student":
                                page.locator(".idn-notification-dot").wait_for(state="visible", timeout=5000)
                            elif user is not None:
                                page.wait_for_timeout(150)
                                if page.locator(".idn-notification-dot").is_visible():
                                    failures.append(f"{width}x{height} {role_name}: unread bell leaked across users")
                            if role_name == "guest":
                                page.locator('input[name="q"]').fill("Python")
                                page.locator('.home-search button[type="submit"]').click()
                                page.wait_for_load_state("networkidle")
                                if page.url.split("?")[0].rstrip("/") != self.live_server_url + "/opportunities":
                                    failures.append(f"{width}x{height} guest: search form navigation failed ({page.url})")
                        except Exception as exc:
                            failures.append(f"{width}x{height} {role_name}: {exc}")
                        finally:
                            context.close()
                        if page_errors:
                            failures.append(f"{width}x{height} {role_name} JS errors: {page_errors}")
                        if bad_responses:
                            failures.append(f"{width}x{height} {role_name} HTTP errors: {bad_responses}")
            finally:
                browser.close()
        return failures