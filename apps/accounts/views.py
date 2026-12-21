import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LogoutView
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render, resolve_url
from django.urls import NoReverseMatch, reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView, RedirectView

from . import conf, throttle
from .audit import log_event
from .forms import (
    AdminLoginForm,
    ChangePasswordForm,
    EmailOnlyForm,
    EmployerRegistrationForm,
    ForgotPasswordForm,
    LoginForm,
    OtpOnlyForm,
    ResetPasswordForm,
    StudentRegistrationForm,
    VerifyEmailForm,
)
from .models import OtpPurpose, User, UserRole, UserStatus
from . import services
from .services import OtpRateLimited, RegistrationError, VerifyStatus

SESSION_VERIFY_EMAIL = "accounts_verify_email"
SESSION_RESET_IDENTIFIER = "accounts_reset_identifier"
SESSION_2FA_USER = "accounts_2fa_user_id"
SESSION_2FA_AT = "accounts_2fa_at"
SESSION_2FA_NEXT = "accounts_2fa_next"

NEUTRAL_OTP_MESSAGE = "Nếu thông tin hợp lệ, mã xác thực đã được gửi tới email của bạn."


def get_role_home_url(user) -> str:
    """URL trang chủ theo vai trò; nếu app đích chưa có thì dùng LOGIN_REDIRECT_URL/'/'."""
    if getattr(user, "role", None) == UserRole.EMPLOYER:
        from apps.companies.models import CompanyProfile, CompanyStaffGrant
        if not CompanyProfile.objects.filter(user=user).exists() and CompanyStaffGrant.objects.filter(user=user).exists():
            return reverse("companies:staff-home")
    name = conf.role_home_url_names().get(getattr(user, "role", ""))
    if name:
        try:
            return reverse(name)
        except NoReverseMatch:
            pass
    fallback = getattr(settings, "LOGIN_REDIRECT_URL", "/")
    try:
        target = resolve_url(fallback)
    except NoReverseMatch:
        return "/"
    # tránh vòng lặp accounts:home -> accounts:home
    return "/" if target == reverse("accounts:home") else target


def safe_next_url(request, default: str) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return default


def start_session(request, user):
    login(request, user, backend=conf.BACKEND_PATH)


class SafeLogoutView(LogoutView):
    """GET offers confirmation; only CSRF-protected POST ends a session."""

    http_method_names = ["get", "post", "options"]
    next_page = "accounts:login"

    def get(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        return render(request, "accounts/logout_confirm.html")


class RedirectAuthenticatedMixin:
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(get_role_home_url(request.user))
        return super().dispatch(request, *args, **kwargs)


class AuthPageMixin(RedirectAuthenticatedMixin):
    """Trang auth không cache, che tham số nhạy cảm khỏi báo lỗi."""

    @method_decorator(never_cache)
    @method_decorator(sensitive_post_parameters())
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)


# ----------------------------------------------------------------- Đăng ký (MD001, MD015)
class BaseRegisterView(AuthPageMixin, FormView):
    template_name = "accounts/register.html"
    role = None
    heading = ""
    login_role = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(heading=self.heading, role=self.role, login_role=self.login_role)
        return ctx

    def form_valid(self, form):
        ip = throttle.client_ip(self.request)
        if throttle.is_blocked("register", ip, conf.register_max_per_hour_per_ip()):
            log_event("register_throttled", request=self.request, level=logging.WARNING)
            form.add_error(None, "Bạn đã gửi quá nhiều yêu cầu đăng ký. Vui lòng thử lại sau.")
            return self.form_invalid(form)
        throttle.hit("register", ip, 3600)
        try:
            result = services.register_account(
                role=self.role,
                email=form.cleaned_data["email"],
                phone=form.cleaned_data.get("phone"),
                password=form.cleaned_data["password1"],
                profile=form.get_profile(),
                request=self.request,
            )
        except RegistrationError as exc:
            for field, errs in exc.errors.items():
                for err in errs:
                    form.add_error(field if field in form.fields else None, err)
            return self.form_invalid(form)

        self.request.session[SESSION_VERIFY_EMAIL] = result.user.email
        if result.email_sent:
            messages.success(self.request, "Đăng ký thành công. Mã xác thực đã được gửi tới email của bạn.")
        else:
            messages.warning(
                self.request, "Tài khoản đã được tạo nhưng chưa gửi được mã. Hãy bấm \"Gửi lại mã\" ở bước tiếp theo."
            )
        return redirect("accounts:verify-email")


class StudentRegisterView(BaseRegisterView):
    form_class = StudentRegistrationForm
    role = UserRole.STUDENT
    heading = "Tạo tài khoản sinh viên"
    login_role = "STUDENT"


class EmployerRegisterView(BaseRegisterView):
    form_class = EmployerRegistrationForm
    role = UserRole.EMPLOYER
    heading = "Tạo tài khoản doanh nghiệp"
    login_role = "EMPLOYER"


# ------------------------------------------------------------------ Xác thực (MD002)
class VerifyEmailView(AuthPageMixin, FormView):
    template_name = "accounts/verify_otp.html"
    form_class = VerifyEmailForm
    extra_context = {
        "heading": "Xác thực tài khoản",
        "lead": "Nhập mã OTP gồm 6 chữ số đã gửi tới email. Mã có hiệu lực trong 5 phút.",
        "show_email": True,
        "resend_url": reverse_lazy("accounts:resend-otp"),
    }

    def get_initial(self):
        return {"email": self.request.session.get(SESSION_VERIFY_EMAIL, "")}

    def form_valid(self, form):
        result, user = services.verify_registration(
            email=form.cleaned_data["email"], code=form.cleaned_data["code"], request=self.request
        )
        status = result.status
        if result.ok:
            self.request.session.pop(SESSION_VERIFY_EMAIL, None)
            start_session(self.request, user)
            messages.success(self.request, "Xác thực thành công. Chào mừng bạn đến với InternDN!")
            return redirect(get_role_home_url(user))
        if status is VerifyStatus.ALREADY_ACTIVE:
            messages.info(self.request, "Tài khoản đã được xác thực. Hãy đăng nhập.")
            return redirect("accounts:login")
        if status is VerifyStatus.LOCKED:
            form.add_error(None, "Tài khoản đã bị khóa. Vui lòng liên hệ quản trị viên.")
        elif status is VerifyStatus.EXPIRED:
            form.add_error("code", "Mã đã hết hạn. Hãy bấm \"Gửi lại mã\" để nhận mã mới.")
        elif status is VerifyStatus.EXHAUSTED:
            form.add_error("code", "Bạn đã nhập sai quá số lần cho phép. Hãy yêu cầu mã mới.")
        elif status is VerifyStatus.INVALID:
            form.add_error("code", f"Mã không đúng. Bạn còn {result.remaining_attempts} lần thử.")
        else:
            form.add_error("code", "Mã không hợp lệ hoặc đã hết hạn. Hãy yêu cầu mã mới.")
        return self.form_invalid(form)


class ResendOtpView(AuthPageMixin, FormView):
    template_name = "accounts/resend_otp.html"
    form_class = EmailOnlyForm
    success_url = reverse_lazy("accounts:verify-email")

    def get_initial(self):
        return {"email": self.request.session.get(SESSION_VERIFY_EMAIL, "")}

    def form_valid(self, form):
        ip = throttle.client_ip(self.request)
        if throttle.is_blocked("otp_request", ip, conf.otp_request_max_per_hour_per_ip()):
            form.add_error(None, "Bạn đã yêu cầu quá nhiều lần. Vui lòng thử lại sau.")
            return self.form_invalid(form)
        throttle.hit("otp_request", ip, 3600)
        email = form.cleaned_data["email"]
        try:
            services.resend_registration_otp(email=email, request=self.request)
        except OtpRateLimited as exc:
            form.add_error(None, f"Vui lòng chờ {exc.retry_after} giây trước khi yêu cầu mã mới.")
            return self.form_invalid(form)
        self.request.session[SESSION_VERIFY_EMAIL] = email
        messages.info(self.request, NEUTRAL_OTP_MESSAGE)
        return super().form_valid(form)


# ---------------------------------------------------------------- Đăng nhập (MD003)
class LoginView(AuthPageMixin, FormView):
    template_name = "accounts/login.html"
    form_class = LoginForm

    def get_initial(self):
        role = self.request.GET.get("role", UserRole.STUDENT)
        return {"role": role if role in (UserRole.STUDENT, UserRole.EMPLOYER) else UserRole.STUDENT}

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = ctx["form"]
        role = form["role"].value() or UserRole.STUDENT
        ctx["active_role"] = role
        ctx["next"] = self.request.POST.get("next") or self.request.GET.get("next", "")
        return ctx

    def form_valid(self, form):
        user = form.user
        start_session(self.request, user)
        log_event("login_success", actor=user, target=user, request=self.request, scope="login")
        return HttpResponseRedirect(safe_next_url(self.request, get_role_home_url(user)))

    def form_invalid(self, form):
        if form.blocked_user is not None and form.blocked_user.status == "PENDING":
            self.request.session[SESSION_VERIFY_EMAIL] = form.blocked_user.email
        return super().form_invalid(form)


class AdminLoginView(AuthPageMixin, FormView):
    """MD019: cổng quản trị riêng, tùy chọn OTP (ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED)."""

    template_name = "accounts/admin_login.html"
    form_class = AdminLoginForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        user = form.user
        if conf.admin_login_otp_required():
            try:
                services.start_admin_otp(user, request=self.request)
            except OtpRateLimited as exc:
                form.add_error(None, f"Vui lòng chờ {exc.retry_after} giây trước khi yêu cầu mã mới.")
                return self.form_invalid(form)
            self.request.session[SESSION_2FA_USER] = user.pk
            self.request.session[SESSION_2FA_AT] = timezone.now().isoformat()
            self.request.session[SESSION_2FA_NEXT] = safe_next_url(self.request, "")
            return redirect("accounts:admin-login-otp")
        start_session(self.request, user)
        log_event("admin_login_success", actor=user, target=user, request=self.request)
        return HttpResponseRedirect(safe_next_url(self.request, get_role_home_url(user)))


class AdminLoginOtpView(AuthPageMixin, FormView):
    template_name = "accounts/verify_otp.html"
    form_class = OtpOnlyForm
    extra_context = {
        "heading": "Xác thực đăng nhập quản trị",
        "lead": "Nhập mã OTP đã gửi tới email quản trị. Mã có hiệu lực trong 5 phút.",
        "show_email": False,
        "resend_url": None,
        "resend_post": True,
    }

    def _pending_user(self):
        session = self.request.session
        user_id, started = session.get(SESSION_2FA_USER), session.get(SESSION_2FA_AT)
        if not user_id or not started:
            return None
        try:
            started_at = datetime.fromisoformat(started)
        except ValueError:
            return None
        if timezone.now() - started_at > timedelta(seconds=conf.otp_ttl_seconds() * 2):
            return None
        return User.objects.filter(pk=user_id, role=UserRole.ADMIN, admin_removed_at__isnull=True,
                                   is_active=True, status=UserStatus.ACTIVE).first()

    def _reset(self):
        for key in (SESSION_2FA_USER, SESSION_2FA_AT, SESSION_2FA_NEXT):
            self.request.session.pop(key, None)

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated and self._pending_user() is None:
            self._reset()
            messages.error(request, "Phiên xác thực đã hết hạn. Vui lòng đăng nhập lại.")
            return redirect("accounts:admin-login")
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if request.POST.get("resend"):
            user = self._pending_user()
            try:
                services.start_admin_otp(user, request=request)
                messages.info(request, "Đã gửi lại mã xác thực.")
            except OtpRateLimited as exc:
                messages.error(request, f"Vui lòng chờ {exc.retry_after} giây trước khi yêu cầu mã mới.")
            return redirect("accounts:admin-login-otp")
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        user = self._pending_user()
        if user is None or not user.can_login:
            self._reset()
            return redirect("accounts:admin-login")
        result = services.verify_otp(user, OtpPurpose.LOGIN_2FA, form.cleaned_data["code"])
        if result.ok:
            next_url = self.request.session.get(SESSION_2FA_NEXT) or get_role_home_url(user)
            self._reset()
            start_session(self.request, user)
            log_event("admin_login_success", actor=user, target=user, request=self.request, second_factor=True)
            return HttpResponseRedirect(next_url)
        log_event("admin_login_otp_failed", target=user, request=self.request, level=logging.WARNING, result=result.status.value)
        if result.status in (VerifyStatus.EXHAUSTED, VerifyStatus.EXPIRED, VerifyStatus.NOT_FOUND):
            self._reset()
            messages.error(self.request, "Mã xác thực hết hạn hoặc nhập sai quá số lần. Vui lòng đăng nhập lại.")
            return redirect("accounts:admin-login")
        form.add_error("code", f"Mã không đúng. Bạn còn {result.remaining_attempts} lần thử.")
        return self.form_invalid(form)


class RoleHomeRedirectView(LoginRequiredMixin, RedirectView):
    """accounts:home — điểm vào sau đăng nhập, chuyển theo vai trò."""

    def get_redirect_url(self, *args, **kwargs):
        return get_role_home_url(self.request.user)


# ------------------------------------------------------- Quên / đổi mật khẩu (MD003, 006, 019)
class ForgotPasswordView(AuthPageMixin, FormView):
    template_name = "accounts/forgot_password.html"
    form_class = ForgotPasswordForm
    success_url = reverse_lazy("accounts:reset-password")

    def form_valid(self, form):
        ip = throttle.client_ip(self.request)
        if not throttle.is_blocked("otp_request", ip, conf.otp_request_max_per_hour_per_ip()):
            throttle.hit("otp_request", ip, 3600)
            services.request_password_reset(identifier=form.cleaned_data["identifier"], request=self.request)
        self.request.session[SESSION_RESET_IDENTIFIER] = form.cleaned_data["identifier"]
        messages.info(self.request, NEUTRAL_OTP_MESSAGE)
        return super().form_valid(form)


class ResetPasswordView(AuthPageMixin, FormView):
    template_name = "accounts/reset_password.html"
    form_class = ResetPasswordForm
    success_url = reverse_lazy("accounts:login")

    def get_initial(self):
        return {"identifier": self.request.session.get(SESSION_RESET_IDENTIFIER, "")}

    def form_valid(self, form):
        result = services.reset_password(
            identifier=form.cleaned_data["identifier"],
            code=form.cleaned_data["code"],
            new_password=form.cleaned_data["new_password1"],
            request=self.request,
        )
        if result.ok:
            self.request.session.pop(SESSION_RESET_IDENTIFIER, None)
            messages.success(self.request, "Đặt lại mật khẩu thành công. Hãy đăng nhập bằng mật khẩu mới.")
            return super().form_valid(form)
        if result.status is VerifyStatus.INVALID:
            form.add_error("code", f"Mã không đúng. Bạn còn {result.remaining_attempts} lần thử.")
        elif result.status is VerifyStatus.EXHAUSTED:
            form.add_error("code", "Bạn đã nhập sai quá số lần cho phép. Hãy yêu cầu mã mới.")
        else:
            form.add_error("code", "Mã không hợp lệ hoặc đã hết hạn. Hãy yêu cầu mã mới.")
        return self.form_invalid(form)


class ChangePasswordView(LoginRequiredMixin, FormView):
    template_name = "accounts/change_password.html"
    form_class = ChangePasswordForm

    @method_decorator(sensitive_post_parameters())
    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse("accounts:change-password")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        kwargs["require_otp"] = conf.change_password_otp_required()
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["require_otp"] = conf.change_password_otp_required()
        return ctx

    def form_valid(self, form):
        user = self.request.user
        if form.require_otp:
            result = services.verify_otp(user, OtpPurpose.CHANGE_PASSWORD, form.cleaned_data["code"])
            if not result.ok:
                if result.status is VerifyStatus.INVALID:
                    form.add_error("code", f"Mã không đúng. Bạn còn {result.remaining_attempts} lần thử.")
                else:
                    form.add_error("code", "Mã không hợp lệ, đã hết hạn hoặc nhập sai quá số lần. Hãy gửi lại mã.")
                return self.form_invalid(form)
        services.change_password(user=user, new_password=form.cleaned_data["new_password1"], request=self.request)
        update_session_auth_hash(self.request, user)  # giữ phiên hiện tại, các phiên khác mất hiệu lực
        messages.success(self.request, "Đổi mật khẩu thành công.")
        return super().form_valid(form)


class ChangePasswordSendOtpView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        if not conf.change_password_otp_required():
            return redirect("accounts:change-password")
        try:
            services.send_change_password_otp(request.user, request=request)
            messages.info(request, "Mã xác thực đã được gửi tới email của bạn.")
        except OtpRateLimited as exc:
            messages.error(request, f"Vui lòng chờ {exc.retry_after} giây trước khi yêu cầu mã mới.")
        return redirect("accounts:change-password")
