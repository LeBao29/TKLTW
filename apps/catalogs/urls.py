from django.urls import path

from . import views

app_name = "catalogs"

urlpatterns = [
    path("", views.CatalogIndexView.as_view(), name="index"),
    # MD088: Lĩnh vực & vị trí học việc
    path("positions/", views.PositionListView.as_view(), name="position-list"),
    path("positions/create/", views.PositionCreateView.as_view(), name="position-create"),
    path("positions/<int:pk>/edit/", views.PositionUpdateView.as_view(), name="position-edit"),
    path("positions/<int:pk>/delete/", views.PositionDeleteView.as_view(), name="position-delete"),
    # MD089: Kỹ năng
    path("skills/", views.SkillListView.as_view(), name="skill-list"),
    path("skills/create/", views.SkillCreateView.as_view(), name="skill-create"),
    path("skills/<int:pk>/edit/", views.SkillUpdateView.as_view(), name="skill-edit"),
    path("skills/<int:pk>/delete/", views.SkillDeleteView.as_view(), name="skill-delete"),
    # MD090: Trường & Ngành học
    path("schools/", views.SchoolListView.as_view(), name="school-list"),
    path("schools/create/", views.SchoolCreateView.as_view(), name="school-create"),
    path("schools/<int:pk>/edit/", views.SchoolUpdateView.as_view(), name="school-edit"),
    path("schools/<int:pk>/delete/", views.SchoolDeleteView.as_view(), name="school-delete"),
    path("majors/", views.MajorListView.as_view(), name="major-list"),
    path("majors/create/", views.MajorCreateView.as_view(), name="major-create"),
    path("majors/<int:pk>/edit/", views.MajorUpdateView.as_view(), name="major-edit"),
    path("majors/<int:pk>/delete/", views.MajorDeleteView.as_view(), name="major-delete"),
]
