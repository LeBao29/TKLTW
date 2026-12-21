from django.urls import path

from . import admin_views as v

app_name = "accounts_admin"

urlpatterns = [
    path("students/", v.StudentListView.as_view(), name="student-list"),
    path("students/<int:pk>/", v.StudentDetailView.as_view(), name="student-detail"),
    path("students/<int:pk>/files/<slug:file_kind>/<int:file_id>/", v.StudentProfileFileView.as_view(), name="student-profile-file"),
    path("students/<int:pk>/<slug:action>/", v.StudentStatusView.as_view(), name="student-status"),
    path("employers/", v.EmployerListView.as_view(), name="employer-list"),
    path("employers/<int:pk>/", v.EmployerDetailView.as_view(), name="employer-detail"),
    path("employers/<int:pk>/files/<slug:file_kind>/<int:file_id>/", v.EmployerProfileFileView.as_view(), name="employer-profile-file"),
    path("employers/<int:pk>/<slug:action>/", v.EmployerStatusView.as_view(), name="employer-status"),
    path("admins/", v.AdminUserListView.as_view(), name="admin-list"),
    path("admins/new/", v.AdminCreateView.as_view(), name="admin-create"),
    path("admins/<int:pk>/access/", v.UserAccessView.as_view(), name="admin-access"),
    path("admins/<int:pk>/delete/", v.AdminRemoveView.as_view(), name="admin-delete"),
    path("groups/", v.GroupListView.as_view(), name="group-list"),
    path("groups/<int:pk>/", v.GroupEditView.as_view(), name="group-edit"),
]
