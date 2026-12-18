
from django.urls import path

from . import views


app_name = "interviews"

urlpatterns = [
    path("calendar/", views.employer_calendar, name="employer-calendar"),
    path(
        "<int:application_id>/",
        views.interview_list,
        name="list",
    ),
    path(
        "<int:application_id>/schedule/",
        views.interview_schedule,
        name="schedule",
    ),
    path(
        "<int:application_id>/<int:interview_id>/status/",
        views.interview_update_status,
        name="update-status",
    ),
]
