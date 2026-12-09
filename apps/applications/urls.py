
from django.urls import path

from . import views


app_name = "applications"

urlpatterns = [
    path(
        "student/",
        views.student_application_list,
        name="student-list",
    ),
    path(
        "employer/",
        views.employer_application_list,
        name="employer-list",
    ),
    path(
        "submit/<int:opportunity_id>/",
        views.application_submit,
        name="submit",
    ),
    path(
        "<int:pk>/",
        views.application_detail,
        name="detail",
    ),
    path(
        "<int:pk>/withdraw/",
        views.application_withdraw,
        name="withdraw",
    ),
    path(
        "<int:pk>/accept/",
        views.application_accept,
        name="accept",
    ),
    path(
        "<int:pk>/status/",
        views.application_update_status,
        name="update-status",
    ),
    path(
        "<int:pk>/cv/",
        views.application_download_cv,
        name="download-cv",
    ),
]
