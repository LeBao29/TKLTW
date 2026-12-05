import re
from pathlib import Path

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.accounts import rbac
from apps.accounts.models import User, UserRole, UserStatus

STUB_TEMPLATES = Path(__file__).resolve().parent / "templates"

TEST_TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [STUB_TEMPLATES],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

PASSWORD = "Matkhau123"


@override_settings(
    ROOT_URLCONF="apps.accounts.tests.urls",
    TEMPLATES=TEST_TEMPLATES,
    AUTHENTICATION_BACKENDS=["apps.accounts.backends.EmailOrPhoneBackend"],
    LOGIN_URL="accounts:login",
    LOGIN_REDIRECT_URL="accounts:home",
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class AccountsTestCase(TestCase):
    """Test độc lập với config/ và layouts/ của nhóm: urlconf và layout giả nằm trong tests/."""

    def setUp(self):
        cache.clear()
        mail.outbox.clear()

    def make_user(self, email="sv@example.com", password=PASSWORD, role=UserRole.STUDENT,
                  status=UserStatus.ACTIVE, phone=None, **extra):
        return User.objects.create_user(email, password, role=role, status=status, phone=phone, **extra)

    def last_code(self) -> str:
        match = re.search(r"là: (\d{6})", mail.outbox[-1].body)
        assert match, "Không tìm thấy OTP trong email"
        return match.group(1)

    def is_logged_in(self) -> bool:
        return "_auth_user_id" in self.client.session

    BACKEND = "apps.accounts.backends.EmailOrPhoneBackend"

    def make_admin(self, email="ad@example.com", codes=(), groups=(), superuser=False):
        user = User.objects.create_user(
            email, PASSWORD, role=UserRole.ADMIN, status=UserStatus.ACTIVE, is_staff=True, is_superuser=superuser
        )
        if codes:
            user.user_permissions.set(rbac.permissions_for(codes))
        if groups:
            user.groups.set(groups)
        return User.objects.get(pk=user.pk)  # bỏ cache quyền

    def login_as(self, user):
        self.client.force_login(user, backend=self.BACKEND)
        return user

    def fresh(self, user):
        return User.objects.get(pk=user.pk)
