import logging

from django.test import Client
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus

from .base import PASSWORD, AccountsTestCase

BACKEND = "apps.accounts.backends.EmailOrPhoneBackend"
GENERIC = "Email/số điện thoại hoặc mật khẩu không đúng."


class LoginTests(AccountsTestCase):
    def post(self, identifier, password=PASSWORD, role="STUDENT", **extra):
        return self.client.post(reverse("accounts:login"), {"identifier": identifier, "password": password, "role": role, **extra})

    def test_get_renders_both_tabs(self):
        resp = self.client.get(reverse("accounts:login") + "?role=EMPLOYER")
        self.assertContains(resp, "Sinh viên")
        self.assertContains(resp, "Doanh nghiệp")
        self.assertContains(resp, reverse("accounts:register-employer"))

    def test_login_by_email_case_insensitive_and_by_phone(self):
        self.make_user("sv@example.com", phone="0912345678")
        self.assertEqual(self.post("SV@Example.com").status_code, 302)
        self.assertTrue(self.is_logged_in())
        self.client.logout()
        self.assertEqual(self.post("+84 912 345 678").status_code, 302)
        self.assertTrue(self.is_logged_in())

    def test_employer_tab(self):
        self.make_user("dn@example.com", role=UserRole.EMPLOYER)
        self.assertEqual(self.post("dn@example.com", role="EMPLOYER").status_code, 302)

    def test_wrong_password_and_unknown_user_same_message(self):
        self.make_user("sv@example.com")
        r1 = self.post("sv@example.com", "SaiMatKhau1")
        r2 = self.post("khong@example.com", "SaiMatKhau1")
        self.assertContains(r1, GENERIC)
        self.assertContains(r2, GENERIC)
        self.assertFalse(self.is_logged_in())

    def test_pending_account_gets_verify_guidance(self):
        self.make_user("sv@example.com", status=UserStatus.PENDING)
        resp = self.post("sv@example.com")
        self.assertContains(resp, "chưa được xác thực")
        self.assertContains(resp, reverse("accounts:verify-email"))
        self.assertFalse(self.is_logged_in())

    def test_locked_account_cannot_login(self):
        self.make_user("sv@example.com", status=UserStatus.LOCKED)
        self.assertContains(self.post("sv@example.com"), "Tài khoản đã bị khóa")
        self.assertFalse(self.is_logged_in())

    def test_locked_account_wrong_password_does_not_reveal_status(self):
        self.make_user("sv@example.com", status=UserStatus.LOCKED)
        self.assertContains(self.post("sv@example.com", "SaiMatKhau1"), GENERIC)

    def test_wrong_tab_is_rejected(self):
        self.make_user("sv@example.com")
        self.assertContains(self.post("sv@example.com", role="EMPLOYER"), GENERIC)
        self.assertFalse(self.is_logged_in())

    def test_admin_cannot_use_public_login(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN)
        for role in ("STUDENT", "EMPLOYER"):
            self.assertContains(self.post("ad@example.com", role=role), GENERIC)
        self.assertFalse(self.is_logged_in())

    def test_throttle_after_five_failures_blocks_even_correct_password(self):
        self.make_user("sv@example.com")
        for _ in range(5):
            self.post("sv@example.com", "SaiMatKhau1")
        resp = self.post("sv@example.com")
        self.assertContains(resp, "sai quá nhiều lần")
        self.assertFalse(self.is_logged_in())

    def test_success_resets_failure_counter(self):
        self.make_user("sv@example.com")
        for _ in range(4):
            self.post("sv@example.com", "SaiMatKhau1")
        self.assertEqual(self.post("sv@example.com").status_code, 302)
        self.client.logout()
        for _ in range(4):
            self.post("sv@example.com", "SaiMatKhau1")
        self.assertEqual(self.post("sv@example.com").status_code, 302)

    def test_next_url_only_same_host(self):
        self.make_user("sv@example.com")
        resp = self.post("sv@example.com", next="/accounts/password/change/")
        self.assertEqual(resp.url, "/accounts/password/change/")
        self.client.logout()
        resp = self.post("sv@example.com", next="https://evil.example/steal")
        self.assertNotIn("evil", resp.url)

    def test_locked_during_session_loses_access(self):
        user = self.make_user("sv@example.com")
        self.client.force_login(user, backend=BACKEND)
        self.assertEqual(self.client.get(reverse("accounts:change-password")).status_code, 200)
        user.status = UserStatus.LOCKED
        user.save(update_fields=["status"])
        resp = self.client.get(reverse("accounts:change-password"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_logout_requires_post(self):
        self.client.force_login(self.make_user(), backend=BACKEND)
        self.assertContains(self.client.get(reverse("accounts:logout")), "Xác nhận đăng xuất")
        self.assertTrue(self.is_logged_in())
        self.assertEqual(self.client.post(reverse("accounts:logout")).status_code, 302)
        self.assertFalse(self.is_logged_in())

    def test_logout_direct_guest_and_csrf(self):
        url = reverse("accounts:logout")
        self.assertRedirects(self.client.get(url), reverse("accounts:login"))
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.make_user(), backend=BACKEND)
        self.assertEqual(client.get(url).status_code, 200)
        self.assertEqual(client.post(url).status_code, 403)
        self.assertIn("_auth_user_id", client.session)
        self.assertEqual(client.post(url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}).status_code, 302)
        self.assertNotIn("_auth_user_id", client.session)

    def test_home_redirects_by_role_with_fallback(self):
        self.client.force_login(self.make_user(), backend=BACKEND)
        resp = self.client.get(reverse("accounts:home"))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, "/")  # app đích chưa có -> dự phòng, không lặp vô hạn

    def test_security_log_never_contains_secrets(self):
        self.make_user("sv@example.com")
        with self.assertLogs("accounts.security", level=logging.INFO) as logs:
            self.post("sv@example.com", "SaiMatKhau1")
        joined = "\n".join(logs.output)
        self.assertIn("login_failed", joined)
        self.assertNotIn("SaiMatKhau1", joined)


class AdminLoginTests(AccountsTestCase):
    def post(self, identifier, password=PASSWORD):
        return self.client.post(reverse("accounts:admin-login"), {"identifier": identifier, "password": password})

    def test_admin_success(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN, is_staff=True)
        self.assertEqual(self.post("ad@example.com").status_code, 302)
        self.assertTrue(self.is_logged_in())

    def test_non_admin_rejected_with_generic_message(self):
        self.make_user("sv@example.com")
        self.assertContains(self.post("sv@example.com"), GENERIC)
        self.assertFalse(self.is_logged_in())

    def test_locked_admin_rejected(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN, status=UserStatus.LOCKED)
        self.assertContains(self.post("ad@example.com"), "Tài khoản đã bị khóa")

    def test_admin_throttle_is_separate_from_public_scope(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN)
        for _ in range(5):
            self.post("ad@example.com", "SaiMatKhau1")
        self.assertContains(self.post("ad@example.com"), "sai quá nhiều lần")

    def test_otp_flow_when_enabled(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN)
        with self.settings(ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED=True):
            resp = self.post("ad@example.com")
            self.assertRedirects(resp, reverse("accounts:admin-login-otp"))
            self.assertFalse(self.is_logged_in())  # đúng mật khẩu nhưng chưa có phiên
            code = self.last_code()
            wrong = "000000" if code != "000000" else "111111"
            self.assertContains(self.client.post(reverse("accounts:admin-login-otp"), {"code": wrong}), "còn 4 lần thử")
            self.assertFalse(self.is_logged_in())
            resp = self.client.post(reverse("accounts:admin-login-otp"), {"code": code})
            self.assertEqual(resp.status_code, 302)
            self.assertTrue(self.is_logged_in())

    def test_otp_page_requires_password_step_first(self):
        with self.settings(ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED=True):
            resp = self.client.get(reverse("accounts:admin-login-otp"))
            self.assertRedirects(resp, reverse("accounts:admin-login"))

    def test_otp_five_wrong_attempts_send_admin_back_to_login(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN)
        with self.settings(ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED=True):
            self.post("ad@example.com")
            code = self.last_code()
            wrong = "000000" if code != "000000" else "111111"
            for _ in range(4):
                self.client.post(reverse("accounts:admin-login-otp"), {"code": wrong})
            resp = self.client.post(reverse("accounts:admin-login-otp"), {"code": wrong})
            self.assertRedirects(resp, reverse("accounts:admin-login"))
            resp = self.client.post(reverse("accounts:admin-login-otp"), {"code": code})
            self.assertRedirects(resp, reverse("accounts:admin-login"))
            self.assertFalse(self.is_logged_in())

    def test_otp_resend(self):
        self.make_user("ad@example.com", role=UserRole.ADMIN)
        with self.settings(ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED=True):
            self.post("ad@example.com")
            resp = self.client.post(reverse("accounts:admin-login-otp"), {"resend": "1"}, follow=True)
            self.assertContains(resp, "chờ")  # cooldown 60s ngay sau lần gửi đầu
