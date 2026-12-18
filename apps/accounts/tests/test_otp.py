from datetime import timedelta

from django.utils import timezone
from django.db import IntegrityError, transaction
from django.test import override_settings

from apps.accounts import services
from apps.accounts.models import OtpPurpose, VerificationToken
from apps.accounts.services import OtpRateLimited, VerifyStatus

from .base import AccountsTestCase

P = OtpPurpose.PASSWORD_RESET


class OtpServiceTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.make_user()

    def test_issue_stores_hash_only_and_ttl_5_minutes(self):
        token, code = services.issue_otp(self.user, P)
        self.assertRegex(code, r"^\d{6}$")
        self.assertNotIn(code, token.token_hash)
        self.assertEqual(len(token.token_hash), 64)
        ttl = (token.expires_at - token.created_at).total_seconds()
        self.assertAlmostEqual(ttl, 300, delta=2)

    def test_verify_success_is_single_use(self):
        _t, code = services.issue_otp(self.user, P)
        self.assertTrue(services.verify_otp(self.user, P, code).ok)
        again = services.verify_otp(self.user, P, code)
        self.assertEqual(again.status, VerifyStatus.NOT_FOUND)

    def test_wrong_code_counts_attempts_and_locks_after_five(self):
        _t, code = services.issue_otp(self.user, P)
        wrong = "000000" if code != "000000" else "111111"
        for expected_left in (4, 3, 2, 1):
            res = services.verify_otp(self.user, P, wrong)
            self.assertEqual((res.status, res.remaining_attempts), (VerifyStatus.INVALID, expected_left))
        last = services.verify_otp(self.user, P, wrong)
        self.assertEqual(last.status, VerifyStatus.EXHAUSTED)
        # Sau khi hết lượt, ngay cả mã đúng cũng bị từ chối.
        self.assertEqual(services.verify_otp(self.user, P, code).status, VerifyStatus.EXHAUSTED)
        self.assertEqual(VerificationToken.objects.get().attempts, 5)

    def test_expired_code_rejected(self):
        _t, code = services.issue_otp(self.user, P)
        VerificationToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(services.verify_otp(self.user, P, code).status, VerifyStatus.EXPIRED)

    def test_code_bound_to_purpose_and_user(self):
        _t, code = services.issue_otp(self.user, P)
        self.assertEqual(services.verify_otp(self.user, OtpPurpose.REGISTER, code).status, VerifyStatus.NOT_FOUND)
        other = self.make_user("khac@example.com")
        services.issue_otp(other, P)
        self.assertNotEqual(services.verify_otp(other, P, code).status, VerifyStatus.OK)

    def test_reissue_invalidates_previous_code(self):
        _t1, old = services.issue_otp(self.user, P)
        VerificationToken.objects.update(created_at=timezone.now() - timedelta(minutes=2))  # qua cooldown
        _t2, new = services.issue_otp(self.user, P)
        self.assertNotEqual(old, new)
        self.assertNotEqual(services.verify_otp(self.user, P, old).status, VerifyStatus.OK)
        self.assertTrue(services.verify_otp(self.user, P, new).ok)

    def test_resend_cooldown(self):
        services.issue_otp(self.user, P)
        with self.assertRaises(OtpRateLimited) as ctx:
            services.issue_otp(self.user, P)
        self.assertTrue(0 < ctx.exception.retry_after <= 60)

    def test_hourly_cap(self):
        for _ in range(5):
            services.issue_otp(self.user, P)
            VerificationToken.objects.update(created_at=timezone.now() - timedelta(minutes=30))
        with self.assertRaises(OtpRateLimited):
            services.issue_otp(self.user, P)

    def test_no_active_token(self):
        self.assertEqual(services.verify_otp(self.user, P, "123456").status, VerifyStatus.NOT_FOUND)

    def test_attempts_database_bounds(self):
        token, _ = services.issue_otp(self.user, P)
        for value in (0, 5):
            VerificationToken.objects.filter(pk=token.pk).update(attempts=value)
            token.refresh_from_db()
            self.assertEqual(token.attempts, value)
        for value in (-1, 6):
            with self.subTest(value=value), self.assertRaises(IntegrityError), transaction.atomic():
                VerificationToken.objects.filter(pk=token.pk).update(attempts=value)

    @override_settings(ACCOUNTS_OTP_MAX_ATTEMPTS=9)
    def test_config_cannot_exceed_database_cap(self):
        self.test_wrong_code_counts_attempts_and_locks_after_five()

    @override_settings(ACCOUNTS_OTP_MAX_ATTEMPTS=2)
    def test_lower_config_limit_is_preserved(self):
        token, code = services.issue_otp(self.user, P)
        wrong = "000000" if code != "000000" else "111111"
        self.assertEqual(services.verify_otp(self.user, P, wrong).status, VerifyStatus.INVALID)
        self.assertEqual(services.verify_otp(self.user, P, wrong).status, VerifyStatus.EXHAUSTED)
        token.refresh_from_db()
        self.assertEqual(token.attempts, 2)
