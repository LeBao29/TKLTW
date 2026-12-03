from django.urls import path
from . import views

app_name = "moderation"

urlpatterns = [
    # MD075: Quản lý tài khoản sinh viên
    path("students/", views.StudentAccountListView.as_view(), name="student-list"),
    path("users/<int:pk>/toggle-lock/", views.ToggleUserLockView.as_view(), name="toggle-user-lock"),

    # MD076: Xác minh bằng cấp, chứng chỉ
    path("certificates/", views.CertificateModerationListView.as_view(), name="certificate-list"),
    path("certificates/<int:pk>/review/", views.ReviewCertificateView.as_view(), name="certificate-review"),

    # MD078, MD079: Xác thực & quản lý doanh nghiệp
    path("companies/", views.CompanyModerationListView.as_view(), name="company-list"),
    path("companies/<int:pk>/verify/", views.VerifyCompanyView.as_view(), name="company-verify"),

    # MD031, MD083, MD084, MD085: Kiểm duyệt tin học việc
    path("opportunities/", views.OpportunityModerationListView.as_view(), name="opportunity-list"),
    path("opportunities/<int:pk>/moderate/", views.ModerateOpportunityView.as_view(), name="opportunity-moderate"),

    # MD077, MD080: Gửi báo cáo vi phạm (SV / DN)
    path("reports/new/", views.ReportCreateView.as_view(), name="report-create"),
    path("reports/mine/", views.MyReportListView.as_view(), name="my-reports"),

    # MD086, MD087: Xử lý báo cáo vi phạm (Admin)
    path("reports/", views.AdminReportListView.as_view(), name="report-list"),
    path("reports/<int:pk>/resolve/", views.ResolveReportView.as_view(), name="report-resolve"),

    # MD081, MD082: Tài khoản quản trị & phân quyền
    path("roles/", views.AdminRoleListView.as_view(), name="role-list"),
    path("roles/create/", views.CreateAdminAccountView.as_view(), name="role-create"),
    path("roles/<int:pk>/permissions/", views.EditUserPermissionView.as_view(), name="role-edit"),

    # Nhật ký kiểm duyệt
    path("audit-logs/", views.AuditLogListView.as_view(), name="audit-list"),
]
