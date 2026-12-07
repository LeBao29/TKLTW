from datetime import timedelta

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import OtpPurpose, User, UserStatus, VerificationToken

from .base import PASSWORD, AccountsTestCase

BACKEND = "apps.accounts.backends.EmailOrPhoneBackend"
NEW = "MatKhauMoi456"


class ForgotResetTests(AccountsTestCase):
    def forgot(self, identifier):
        return self.client.post(reverse("accounts:forgot-password"), {"identifier": identifier})

    def reset(self, identifier, code, password=NEW):
        return self.client.post(
            reverse("accounts:reset-password"),
            {"identifier": identifier, "code": code, "new_password1": password, "new_password2": password},
        )

    def test_response_is_identical_for_known_and_unknown_accounts(self):
        self.make_user("sv@example.com")
        known = self.forgot("sv@example.com")
        unknown = self.forgot("khong@example.com")
        self.assertEqual((known.status_code, known.url), (unknown.status_code, unknown.url))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["sv@example.com"])

    def test_pending_and_locked_accounts_get_no_code(self):
        self.make_user("p@example.com", status=UserStatus.PENDING)
        self.make_user("l@example.com", status=UserStatus.LOCKED)
        self.forgot("p@example.com")
        self.forgot("l@example.com")
        self.assertEqual(mail.outbox, [])

    def test_full_flow_by_phone(self):
        user = self.make_user("sv@example.com", phone="0912345678")
        self.forgot("0912345678")
        resp = self.reset("0912345678", self.last_code())
        self.assertRedirects(resp, reverse("accounts:login"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(NEW))
        self.assertFalse(user.check_password(PASSWORD))
        login = self.client.post(reverse("accounts:login"), {"identifier": "sv@example.com", "password": NEW, "role": "STUDENT"})
        self.assertEqual(login.status_code, 302)

    def test_wrong_code_does_not_change_password(self):
        user = self.make_user("sv@example.com")
        self.forgot("sv@example.com")
        code = self.last_code()
        wrong = "000000" if code != "000000" else "111111"
        self.assertContains(self.reset("sv@example.com", wrong), "còn 4 lần thử")
        user.refresh_from_db()
        self.assertTrue(user.check_password(PASSWORD))

    def test_code_is_single_use(self):
        self.make_user("sv@example.com")
        self.forgot("sv@example.com")
        code = self.last_code()
        self.assertEqual(self.reset("sv@example.com", code).status_code, 302)
        self.assertContains(self.reset("sv@example.com", code, "LanBaMatKhau789"), "không hợp lệ")

    def test_expired_code(self):
        self.make_user("sv@example.com")
        self.forgot("sv@example.com")
        VerificationToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertContains(self.reset("sv@example.com", self.last_code()), "không hợp lệ hoặc đã hết hạn")

    def test_weak_password_is_rejected_without_burning_the_code(self):
        self.make_user("sv@example.com")
        self.forgot("sv@example.com")
        code = self.last_code()
        resp = self.reset("sv@example.com", code, "yeu1")
        self.assertContains(resp, "ít nhất 8 ký tự")
        token = VerificationToken.objects.get(purpose=OtpPurpose.PASSWORD_RESET)
        self.assertEqual((token.attempts, token.used_at), (0, None))
        self.assertEqual(self.reset("sv@example.com", code).status_code, 302)

    def test_reset_invalidates_existing_sessions(self):
        user = self.make_user("sv@example.com")
        other = self.client_class()
        other.force_login(user, backend=BACKEND)
        self.assertEqual(other.get(reverse("accounts:change-password")).status_code, 200)
        self.forgot("sv@example.com")
        self.reset("sv@example.com", self.last_code())
        self.assertEqual(other.get(reverse("accounts:change-password")).status_code, 302)

    def test_reset_is_available_for_admin_accounts_too(self):
        user = self.make_user("ad@example.com", role="ADMIN")
        self.forgot("ad@example.com")
        self.assertEqual(self.reset("ad@example.com", self.last_code()).status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password(NEW))


class ChangePasswordTests(AccountsTestCase):
    url = "accounts:change-password"

    def setUp(self):
        super().setUp()
        self.user = self.make_user("sv@example.com")
        self.client.force_login(self.user, backend=BACKEND)

    def change(self, old=PASSWORD, new=NEW, confirm=None, **extra):
        return self.client.post(
            reverse(self.url),
            {"old_password": old, "new_password1": new, "new_password2": confirm or new, **extra},
        )

    def test_login_required(self):
        self.client.logout()
        resp = self.client.get(reverse(self.url))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_success_keeps_current_session(self):
        resp = self.change()
        self.assertRedirects(resp, reverse(self.url))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 200)

    def test_wrong_old_password(self):
        self.assertContains(self.change(old="SaiMatKhau1"), "Mật khẩu hiện tại không đúng.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_weak_mismatch_and_same_password(self):
        self.assertContains(self.change(new="yeu1"), "ít nhất 8 ký tự")
        self.assertContains(self.change(confirm="KhacHan789"), "Mật khẩu xác nhận không khớp.")
        self.assertContains(self.change(new=PASSWORD), "phải khác mật khẩu hiện tại")

    def test_otp_required_when_enabled(self):
        with self.settings(ACCOUNTS_CHANGE_PASSWORD_OTP_REQUIRED=True):
            self.assertContains(self.client.get(reverse(self.url)), "Gửi mã xác thực")
            self.assertContains(self.change(), "Trường này là bắt buộc")  # thiếu mã
            self.client.post(reverse("accounts:change-password-send-otp"))
            code = self.last_code()
            wrong = "000000" if code != "000000" else "111111"
            self.assertContains(self.change(code=wrong), "còn 4 lần thử")
            self.user.refresh_from_db()
            self.assertTrue(self.user.check_password(PASSWORD))
            self.assertRedirects(self.change(code=code), reverse(self.url))
            self.user.refresh_from_db()
            self.assertTrue(self.user.check_password(NEW))

    def test_wrong_old_password_does_not_consume_otp(self):
        with self.settings(ACCOUNTS_CHANGE_PASSWORD_OTP_REQUIRED=True):
            self.client.post(reverse("accounts:change-password-send-otp"))
            code = self.last_code()
            self.change(old="SaiMatKhau1", code=code)
            self.assertEqual(VerificationToken.objects.get().attempts, 0)
            self.assertIsNone(VerificationToken.objects.get().used_at)

    def test_send_otp_endpoint_is_post_only_and_noop_when_disabled(self):
        self.assertEqual(self.client.get(reverse("accounts:change-password-send-otp")).status_code, 405)
        self.client.post(reverse("accounts:change-password-send-otp"))
        self.assertEqual(mail.outbox, [])
