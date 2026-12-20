
from django.urls import path

from . import views, learning_views


app_name = "progress"


urlpatterns = [
    path("", learning_views.student_learning_list, name="student-list"),
    path("<int:application_id>/workspace/", learning_views.workspace, name="workspace"),
    path("<int:application_id>/workspace/files/<int:file_id>/", learning_views.learning_file, name="learning-file"),

    path(
        "<int:application_id>/",
        views.learning_detail,
        name="detail",
    ),

    path(
        "<int:application_id>/create/",
        views.progress_create,
        name="create",
    ),

    path(
        "<int:application_id>/evaluate/",
        views.evaluation_create,
        name="evaluate",
    ),

    path(
        "<int:application_id>/complete/",
        views.learning_complete,
        name="complete",
    ),

]
