from django.urls import path

from . import opportunity_views as ov
from . import report_views as rv
from . import views

app_name = "moderation"

urlpatterns = [
    # Sinh viên và doanh nghiệp gửi báo cáo (MD077, MD080)
    path("reports/new/user/<int:user_id>/", views.ReportUserView.as_view(), name="report-user"),
    path("reports/new/opportunity/<int:opportunity_id>/", views.ReportOpportunityView.as_view(), name="report-opportunity"),
    path("reports/done/<int:pk>/", views.ReportDoneView.as_view(), name="report-done"),
    path("reports/mine/", rv.MyReportListView.as_view(), name="my-reports"),
    path("reports/mine/<int:pk>/", rv.MyReportDetailView.as_view(), name="my-report-detail"),
    # Admin: bằng cấp, chứng chỉ (MD076)
    path("admin/certificates/", views.CertificateListView.as_view(), name="certificate-list"),
    path("admin/certificates/<int:pk>/", views.CertificateDetailView.as_view(), name="certificate-detail"),
    path("admin/certificates/<int:pk>/evidence/", views.CertificateEvidenceView.as_view(), name="certificate-evidence"),
    # Admin: xác thực doanh nghiệp (MD078)
    path("admin/companies/", views.CompanyListView.as_view(), name="company-list"),
    path("admin/companies/<int:pk>/", views.CompanyDetailView.as_view(), name="company-detail"),
    path("admin/legal-documents/<int:pk>/file/", views.LegalDocumentFileView.as_view(), name="legal-document-file"),
    # Admin: tin học việc (MD031, 083, 084, 085)
    path("admin/opportunities/", ov.OpportunityListView.as_view(), name="opportunity-list"),
    path("admin/opportunities/<int:pk>/", ov.OpportunityDetailView.as_view(), name="opportunity-detail"),
    path("admin/opportunities/<int:pk>/review/", ov.OpportunityReviewView.as_view(), name="opportunity-review"),
    path("admin/opportunities/<int:pk>/content-check/", ov.ContentCheckView.as_view(), name="opportunity-content-check"),
    path("admin/opportunities/<int:pk>/remove/", ov.OpportunityRemoveView.as_view(), name="opportunity-remove"),
    # Admin: báo cáo vi phạm (MD086, 087)
    path("admin/reports/", rv.ReportListView.as_view(), name="report-list"),
    path("admin/reports/<int:pk>/", rv.ReportDetailView.as_view(), name="report-detail"),
    path("admin/reports/<int:pk>/take/", rv.ReportTakeView.as_view(), name="report-take"),
    path("admin/reports/<int:pk>/resolve/", rv.ReportResolveView.as_view(), name="report-resolve"),
    path("admin/reports/<int:pk>/reply/", rv.ReportReplyView.as_view(), name="report-reply"),
    path("admin/reports/<int:pk>/evidence/", rv.ReportEvidenceView.as_view(), name="report-evidence"),
]
