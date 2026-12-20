
from django.urls import path

from . import views


app_name = "messaging"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("<int:application_id>/messages/<int:message_id>/edit/", views.edit, name="edit"),
    path("<int:application_id>/messages/<int:message_id>/recall/", views.recall, name="recall"),
    path("<int:application_id>/attachments/<int:message_id>/", views.attachment_download, name="attachment-download"),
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
