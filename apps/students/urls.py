from django.urls import path

from . import views

app_name = "students"

urlpatterns = [
    path("", views.StudentDashboardView.as_view(), name="dashboard"),
    # MD004, MD005: Hồ sơ cá nhân & ảnh đại diện
    path("profile/", views.StudentProfileView.as_view(), name="profile"),
    path("profile/edit/", views.StudentProfileUpdateView.as_view(), name="profile-edit"),
    # Quản lý CV riêng tư
    path("cv/upload/", views.StudentCVUploadView.as_view(), name="cv-upload"),
    path("cv/<int:pk>/set-current/", views.StudentCVSetCurrentView.as_view(), name="cv-set-current"),
    path("cv/<int:pk>/download/", views.StudentCVDownloadView.as_view(), name="cv-download"),
    path("cv/<int:pk>/delete/", views.StudentCVDeleteView.as_view(), name="cv-delete"),
    # MD007, MD008, MD009: Bằng cấp / chứng chỉ & minh chứng
    path("certificates/add/", views.CertificateCreateView.as_view(), name="certificate-create"),
    path("certificates/<int:pk>/edit/", views.CertificateUpdateView.as_view(), name="certificate-edit"),
    path("certificates/<int:pk>/delete/", views.CertificateDeleteView.as_view(), name="certificate-delete"),
    path("certificates/<int:pk>/evidence/", views.CertificateEvidenceDownloadView.as_view(), name="certificate-evidence"),
    # MD010, MD011: Kỹ năng & mức độ thành thạo
    path("skills/add/", views.StudentSkillCreateView.as_view(), name="skill-create"),
    path("skills/<int:pk>/edit/", views.StudentSkillUpdateView.as_view(), name="skill-edit"),
    path("skills/<int:pk>/evidence/", views.StudentSkillEvidenceDownloadView.as_view(), name="skill-evidence"),
    path("skills/<int:pk>/delete/", views.StudentSkillDeleteView.as_view(), name="skill-delete"),
    # MD012, MD013, MD014: Nguyện vọng học việc
    path("preferences/add/", views.PreferenceCreateView.as_view(), name="preference-create"),
    path("preferences/<int:pk>/edit/", views.PreferenceUpdateView.as_view(), name="preference-edit"),
    path("preferences/<int:pk>/delete/", views.PreferenceDeleteView.as_view(), name="preference-delete"),
]
