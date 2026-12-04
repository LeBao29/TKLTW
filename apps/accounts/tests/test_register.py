from datetime import timedelta

from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import User, UserRole, UserStatus, VerificationToken
from apps.accounts.signals import user_registered

from .base import PASSWORD, AccountsTestCase

STUDENT_DATA = {
    "full_name": "Nguyễn Minh", "email": "Minh@Example.com", "phone": "0912345678",
    "school": "ĐH Bách khoa Đà Nẵng", "major": "CNTT", "study_year": "3",
    "password1": PASSWORD, "password2": PASSWORD, "accept_terms": "on",
}
EMPLOYER_DATA = {
    "company_name": "Studio North", "tax_code": "0123456789", "field": "Phát triển phần mềm",
    "address": "Hải Châu, Đà Nẵng", "contact_name": "Trần An", "contact_title": "HR",
    "email": "hr@studio.vn", "phone": "0987654321",
    "password1": PASSWORD, "password2": PASSWORD, "accept_terms": "on",
}


class RegisterStudentTests(AccountsTestCase):
    url = "accounts:register-student"

    def test_get_renders(self):
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 200)

    def test_success_creates_pending_account_and_sends_otp(self):
        received = []
        handler = lambda sender, **kw: received.append(kw)  # noqa: E731
        user_registered.connect(handler, weak=False)
        self.addCleanup(user_registered.disconnect, handler)

        resp = self.client.post(reverse(self.url), STUDENT_DATA)
        self.assertRedirects(resp, reverse("accounts:verify-email"))
        user = User.objects.get(email="minh@example.com")
        self.assertEqual((user.role, user.status, user.phone), (UserRole.STUDENT, UserStatus.PENDING, "0912345678"))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["minh@example.com"])
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["role"], UserRole.STUDENT)
        self.assertEqual(received[0]["profile"]["full_name"], "Nguyễn Minh")
        self.assertEqual(received[0]["profile"]["study_year"], 3)
        self.assertFalse(self.is_logged_in())  # chưa xác thực thì chưa có phiên

    def test_duplicate_email_case_insensitive(self):
        self.make_user("minh@example.com")
        resp = self.client.post(reverse(self.url), STUDENT_DATA)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Email này đã được sử dụng.")
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_phone(self):
        self.make_user("khac@example.com", phone="0912345678")
        resp = self.client.post(reverse(self.url), STUDENT_DATA)
        self.assertContains(resp, "Số điện thoại này đã được sử dụng.")

    def test_invalid_input(self):
        cases = {
            "password1": ("short1", "ít nhất 8 ký tự"),
            "phone": ("12345", "Số điện thoại không hợp lệ"),
            "study_year": ("0", "lớn hơn hoặc bằng"),
        }
        for field, (value, text) in cases.items():
            data = {**STUDENT_DATA, field: value}
            if field == "password1":
                data["password2"] = value
            resp = self.client.post(reverse(self.url), data)
            self.assertContains(resp, text, msg_prefix=field)
            self.assertFalse(User.objects.exists(), field)

    def test_password_mismatch_and_terms_required(self):
        resp = self.client.post(reverse(self.url), {**STUDENT_DATA, "password2": "Khac12345"})
        self.assertContains(resp, "Mật khẩu xác nhận không khớp.")
        data = {k: v for k, v in STUDENT_DATA.items() if k != "accept_terms"}
        resp = self.client.post(reverse(self.url), data)
        self.assertContains(resp, "Bạn cần đồng ý điều khoản sử dụng.")
        self.assertFalse(User.objects.exists())

    def test_receiver_validation_error_rolls_back_everything(self):
        def reject(sender, **kw):
            raise ValidationError({"school": ["Trường không có trong danh mục."]})

        user_registered.connect(reject, weak=False)
        self.addCleanup(user_registered.disconnect, reject)
        resp = self.client.post(reverse(self.url), STUDENT_DATA)
        self.assertContains(resp, "Trường không có trong danh mục.")
        self.assertFalse(User.objects.exists())
        self.assertFalse(VerificationToken.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_mail_failure_keeps_account_and_warns(self):
        with self.settings(EMAIL_BACKEND="apps.accounts.tests.test_register.BrokenBackend"):
            resp = self.client.post(reverse(self.url), STUDENT_DATA, follow=True)
        self.assertTrue(User.objects.filter(email="minh@example.com", status=UserStatus.PENDING).exists())
        self.assertContains(resp, "chưa gửi được mã")

    def test_authenticated_user_redirected_away(self):
        self.client.force_login(self.make_user(), backend="apps.accounts.backends.EmailOrPhoneBackend")
        resp = self.client.get(reverse(self.url))
        self.assertEqual(resp.status_code, 302)

    def test_ip_throttle(self):
        with self.settings(ACCOUNTS_REGISTER_MAX_PER_HOUR_PER_IP=1):
            self.client.post(reverse(self.url), STUDENT_DATA)
            resp = self.client.post(reverse(self.url), {**STUDENT_DATA, "email": "b@example.com", "phone": ""})
        self.assertContains(resp, "quá nhiều yêu cầu đăng ký")
        self.assertEqual(User.objects.count(), 1)

    def test_service_refuses_admin_role(self):
        with self.assertRaises(ValueError):
            services.register_account(role=UserRole.ADMIN, email="x@example.com", password=PASSWORD)


class RegisterEmployerTests(AccountsTestCase):
    url = "accounts:register-employer"

    def test_success_passes_company_profile_to_receiver(self):
        received = []
        handler = lambda sender, **kw: received.append(kw)  # noqa: E731
        user_registered.connect(handler, weak=False)
        self.addCleanup(user_registered.disconnect, handler)
        resp = self.client.post(reverse(self.url), EMPLOYER_DATA)
        self.assertRedirects(resp, reverse("accounts:verify-email"))
        user = User.objects.get(email="hr@studio.vn")
        self.assertEqual((user.role, user.status), (UserRole.EMPLOYER, UserStatus.PENDING))
        profile = received[0]["profile"]
        self.assertEqual(profile["tax_code"], "0123456789")
        self.assertEqual(profile["contact_email"], "hr@studio.vn")
        self.assertEqual(profile["contact_phone"], "0987654321")

    def test_invalid_tax_code(self):
        resp = self.client.post(reverse(self.url), {**EMPLOYER_DATA, "tax_code": "123"})
        self.assertContains(resp, "Mã số thuế gồm 10 chữ số")
        self.assertFalse(User.objects.exists())

    def test_duplicate_tax_code_reported_by_company_app(self):
        def reject(sender, **kw):
            raise ValidationError({"tax_code": ["Mã số thuế đã được đăng ký."]})

        user_registered.connect(reject, weak=False)
        self.addCleanup(user_registered.disconnect, reject)
        resp = self.client.post(reverse(self.url), EMPLOYER_DATA)
        self.assertContains(resp, "Mã số thuế đã được đăng ký.")
        self.assertFalse(User.objects.exists())


class VerifyEmailTests(AccountsTestCase):
    def register(self):
        self.client.post(reverse("accounts:register-student"), STUDENT_DATA)
        return User.objects.get(email="minh@example.com")

    def verify(self, code, email="minh@example.com"):
        return self.client.post(reverse("accounts:verify-email"), {"email": email, "code": code})

    def test_success_activates_and_logs_in(self):
        user = self.register()
        resp = self.verify(self.last_code())
        user.refresh_from_db()
        self.assertEqual(user.status, UserStatus.ACTIVE)
        self.assertIsNotNone(user.verified_at)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(self.is_logged_in())

    def test_wrong_code_then_success(self):
        user = self.register()
        code = self.last_code()
        wrong = "000000" if code != "000000" else "111111"
        resp = self.verify(wrong)
        self.assertContains(resp, "còn 4 lần thử")
        user.refresh_from_db()
        self.assertEqual(user.status, UserStatus.PENDING)
        self.assertEqual(self.verify(code).status_code, 302)

    def test_five_wrong_attempts_block_even_correct_code(self):
        user = self.register()
        code = self.last_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            resp = self.verify(wrong)
        self.assertContains(resp, "sai quá số lần")
        resp = self.verify(code)
        self.assertContains(resp, "sai quá số lần")
        user.refresh_from_db()
        self.assertEqual(user.status, UserStatus.PENDING)

    def test_expired_code(self):
        self.register()
        VerificationToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        resp = self.verify(self.last_code())
        self.assertContains(resp, "đã hết hạn")
        self.assertFalse(self.is_logged_in())

    def test_unknown_email_gets_generic_error(self):
        resp = self.verify("123456", email="khong@example.com")
        self.assertContains(resp, "không hợp lệ hoặc đã hết hạn")

    def test_non_numeric_code_rejected_without_burning_attempt(self):
        self.register()
        resp = self.verify("abc")
        self.assertContains(resp, "gồm 6 chữ số")
        self.assertEqual(VerificationToken.objects.get().attempts, 0)

    def test_already_active_and_locked(self):
        self.make_user("a@example.com")
        self.assertRedirects(self.verify("123456", "a@example.com"), reverse("accounts:login"))
        self.make_user("l@example.com", status=UserStatus.LOCKED)
        self.assertContains(self.verify("123456", "l@example.com"), "đã bị khóa")

    def test_resend_cooldown_and_invalidates_old_code(self):
        self.register()
        old = self.last_code()
        url = reverse("accounts:resend-otp")
        # Ngay sau đăng ký còn trong thời gian chờ 60 giây.
        self.assertContains(self.client.post(url, {"email": "minh@example.com"}), "chờ")
        self.assertEqual(len(mail.outbox), 1)
        VerificationToken.objects.update(created_at=timezone.now() - timedelta(minutes=2))
        self.assertEqual(self.client.post(url, {"email": "minh@example.com"}).status_code, 302)
        self.assertEqual(len(mail.outbox), 2)
        new = self.last_code()
        self.assertContains(self.client.post(url, {"email": "minh@example.com"}), "chờ")
        if new != old:
            self.assertEqual(self.verify(old).status_code, 200)  # mã cũ đã bị vô hiệu hóa
        self.assertEqual(self.verify(new).status_code, 302)

    def test_resend_unknown_or_active_email_is_silent(self):
        url = reverse("accounts:resend-otp")
        self.make_user("a@example.com")
        for email in ("khong@example.com", "a@example.com"):
            resp = self.client.post(url, {"email": email})
            self.assertEqual(resp.status_code, 302)
        self.assertEqual(mail.outbox, [])


from django.core.mail.backends.base import BaseEmailBackend  # noqa: E402


class BrokenBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        raise OSError("SMTP down")
