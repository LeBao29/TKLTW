from django.urls import path

from . import views, staff_views, candidate_profiles

app_name = "companies"

urlpatterns = [
    path('employer/staff/', staff_views.manage_staff, name='staff-manage'),
    path('employer/staff/home/', staff_views.staff_home, name='staff-home'),
    path("employer/staff/applications/<int:application_id>/profile/", candidate_profiles.candidate_profile, name="candidate-profile"),
    path("employer/staff/applications/<int:application_id>/profile/<slug:file_kind>/<int:file_id>/", candidate_profiles.candidate_file, name="candidate-file"),
    # Không gian quản lý doanh nghiệp (EMPLOYER)
    path("employer/", views.CompanyDashboardView.as_view(), name="dashboard"),
    path("employer/profile/", views.CompanyProfileUpdateView.as_view(), name="profile-edit"),
    path("employer/contact/", views.CompanyContactUpdateView.as_view(), name="contact-edit"),
    path("employer/legal/", views.LegalDocumentView.as_view(), name="legal-document"),
    path("employer/legal/<int:pk>/download/", views.LegalDocumentDownloadView.as_view(), name="legal-download"),
    # Trang công khai xem doanh nghiệp (MD059)
    path("companies/", views.PublicCompanyListView.as_view(), name="public-list"),
    path("companies/<int:pk>/", views.PublicCompanyDetailView.as_view(), name="public-detail"),
]
