from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory
from django.views import View

from apps.accounts.models import UserRole, UserStatus
from apps.accounts.permissions import RoleRequiredMixin, role_required

from .base import AccountsTestCase


class EmployerOnly(RoleRequiredMixin, View):
    allowed_roles = (UserRole.EMPLOYER,)

    def get(self, request):
        return HttpResponse("ok")


@role_required(UserRole.ADMIN)
def admin_only(request):
    return HttpResponse("ok")


class PermissionTests(AccountsTestCase):
    def request(self, user):
        req = RequestFactory().get("/x/")
        req.user = user
        return req

    def test_mixin(self):
        view = EmployerOnly.as_view()
        self.assertEqual(view(self.request(self.make_user("a@example.com", role=UserRole.EMPLOYER))).status_code, 200)
        self.assertEqual(view(self.request(AnonymousUser())).status_code, 302)  # -> đăng nhập
        with self.assertRaises(PermissionDenied):
            view(self.request(self.make_user("b@example.com", role=UserRole.STUDENT)))
        with self.assertRaises(PermissionDenied):
            view(self.request(self.make_user("c@example.com", role=UserRole.EMPLOYER, status=UserStatus.LOCKED)))

    def test_decorator(self):
        self.assertEqual(admin_only(self.request(self.make_user("a@example.com", role=UserRole.ADMIN))).status_code, 200)
        self.assertEqual(admin_only(self.request(AnonymousUser())).status_code, 302)
        with self.assertRaises(PermissionDenied):
            admin_only(self.request(self.make_user("b@example.com", role=UserRole.EMPLOYER)))
