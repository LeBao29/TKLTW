"""Quyền theo vai trò dùng chung cho mọi app (kiểm tra ở server, không chỉ ẩn nút)."""
from functools import wraps

from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied
from django.contrib.auth.views import redirect_to_login

from .models import UserStatus


def _allowed(user, roles) -> bool:
    return bool(
        user.is_authenticated
        and user.is_active
        and user.status == UserStatus.ACTIVE
        and (not roles or user.role in roles)
    )


class RoleRequiredMixin(AccessMixin):
    """``allowed_roles = (User.Role.EMPLOYER,)``. Chưa đăng nhập -> chuyển tới đăng nhập; sai vai trò -> 403."""

    allowed_roles: tuple = ()

    def dispatch(self, request, *args, **kwargs):
        if not _allowed(request.user, self.allowed_roles):
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not _allowed(request.user, roles):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
