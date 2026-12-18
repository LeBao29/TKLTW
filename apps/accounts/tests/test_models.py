from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts import validators
from apps.accounts.models import OtpPurpose, User, UserRole, UserStatus, VerificationToken

from .base import PASSWORD, AccountsTestCase


class UserModelTests(AccountsTestCase):
    def test_create_user_defaults_and_hash(self):
        user = User.objects.create_user("  SV@Example.COM ", PASSWORD)
        self.assertEqual(user.email, "sv@example.com")
        self.assertEqual(user.role, UserRole.STUDENT)
        self.assertEqual(user.status, UserStatus.PENDING)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_email_unique_case_insensitive(self):
        self.make_user("a@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("A@EXAMPLE.com", PASSWORD)

    def test_phone_normalized_unique_and_blank_is_null(self):
        u1 = self.make_user("a@example.com", phone="+84 912 345 678")
        self.assertEqual(u1.phone, "0912345678")
        u2 = self.make_user("b@example.com", phone="")
        u3 = self.make_user("c@example.com", phone=None)
        self.assertIsNone(u2.phone)
        self.assertIsNone(u3.phone)  # nhiều tài khoản không có SĐT vẫn hợp lệ
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_user("d@example.com", phone="0912345678")

    def test_check_constraints_reject_bad_role_and_status(self):
        user = self.make_user()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(role="HACKER")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(status="WEIRD")

    def test_create_superuser_is_active_admin(self):
        admin = User.objects.create_superuser("root@example.com", PASSWORD)
        self.assertEqual((admin.role, admin.status), (UserRole.ADMIN, UserStatus.ACTIVE))
        self.assertTrue(admin.is_staff and admin.is_superuser and admin.verified_at)

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", PASSWORD)

    def test_get_by_identifier(self):
        user = self.make_user("a@example.com", phone="0912345678")
        self.assertEqual(User.objects.get_by_identifier(" A@Example.com "), user)
        self.assertEqual(User.objects.get_by_identifier("+84912345678"), user)
        self.assertIsNone(User.objects.get_by_identifier("0999999999"))
        self.assertIsNone(User.objects.get_by_identifier("khong-hop-le"))
        self.assertIsNone(User.objects.get_by_identifier(""))

    def test_can_login_only_when_active(self):
        self.assertTrue(self.make_user("a@example.com").can_login)
        self.assertFalse(self.make_user("b@example.com", status=UserStatus.PENDING).can_login)
        self.assertFalse(self.make_user("c@example.com", status=UserStatus.LOCKED).can_login)

    def test_token_purpose_constraint(self):
        user = self.make_user()
        with self.assertRaises(IntegrityError), transaction.atomic():
            VerificationToken.objects.create(user=user, purpose="X", token_hash="h", expires_at=user.created_at)
        token = VerificationToken.objects.create(
            user=user, purpose=OtpPurpose.REGISTER, token_hash="h", expires_at=user.created_at
        )
        self.assertEqual(token.attempts, 0)


class ValidatorTests(AccountsTestCase):
    def test_phone_variants(self):
        for raw in ("0912345678", "+84912345678", "84912345678", "091 234 5678", "0912.345.678"):
            self.assertEqual(validators.normalize_phone(raw), "0912345678", raw)
        for raw in ("12345", "0212345678", "091234567", "abc", "+8491234567890"):
            with self.assertRaises(ValidationError, msg=raw):
                validators.normalize_phone(raw)

    def test_tax_code(self):
        for ok in ("0123456789", "0123456789-001"):
            validators.validate_tax_code(ok)
        for bad in ("12345", "01234567890", "abcdefghij", "0123456789-1"):
            with self.assertRaises(ValidationError, msg=bad):
                validators.validate_tax_code(bad)

    def test_password_strength(self):
        self.assertEqual(validators.validate_new_password("Matkhau123"), [])
        self.assertTrue(validators.validate_new_password("ngan1"))  # quá ngắn
        self.assertTrue(validators.validate_new_password("chiconchu"))  # thiếu số
        self.assertTrue(validators.validate_new_password("12345678"))  # thiếu chữ
        msgs = validators.validate_new_password("ngan")
        self.assertEqual(len(msgs), len(set(msgs)))  # đã khử trùng lặp
