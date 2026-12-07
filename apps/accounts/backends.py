from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .models import UserStatus


class EmailOrPhoneBackend(ModelBackend):
    """Đăng nhập bằng email hoặc số điện thoại (MD003, MD019).

    Chỉ trả về tài khoản ACTIVE và is_active. Tài khoản PENDING/LOCKED bị từ chối ở đây;
    form đăng nhập tự chẩn đoán để hiển thị hướng dẫn phù hợp. ``get_user`` kế thừa
    ``user_can_authenticate`` nên tài khoản bị khóa giữa chừng sẽ mất phiên ở request kế tiếp.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = username or kwargs.get(UserModel.USERNAME_FIELD)
        if not identifier or password is None:
            return None
        user = UserModel.objects.get_by_identifier(identifier)
        if user is None:
            UserModel().set_password(password)  # cân bằng thời gian, tránh dò tài khoản
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def user_can_authenticate(self, user):
        return bool(user.is_active) and user.status == UserStatus.ACTIVE
