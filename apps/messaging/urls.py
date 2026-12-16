
from django.urls import path

from . import views


app_name = "messaging"

urlpatterns = [
    path("<int:application_id>/updates/", views.updates, name="updates"),
    path(
        "<int:application_id>/",
        views.conversation,
        name="conversation",
    ),
    path(
        "<int:application_id>/read/",
        views.mark_read,
        name="mark-read",
    ),
]
