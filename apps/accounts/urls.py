from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.RoleHomeRedirectView.as_view(), name="home"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),  # Django 5: chỉ nhận POST
    path("register/student/", views.StudentRegisterView.as_view(), name="register-student"),
    path("register/employer/", views.EmployerRegisterView.as_view(), name="register-employer"),
    path("verify/", views.VerifyEmailView.as_view(), name="verify-email"),
    path("verify/resend/", views.ResendOtpView.as_view(), name="resend-otp"),
    path("password/forgot/", views.ForgotPasswordView.as_view(), name="forgot-password"),
    path("password/reset/", views.ResetPasswordView.as_view(), name="reset-password"),
    path("password/change/", views.ChangePasswordView.as_view(), name="change-password"),
    path("password/change/send-otp/", views.ChangePasswordSendOtpView.as_view(), name="change-password-send-otp"),
    path("admin-login/", views.AdminLoginView.as_view(), name="admin-login"),
    path("admin-login/otp/", views.AdminLoginOtpView.as_view(), name="admin-login-otp"),
]
