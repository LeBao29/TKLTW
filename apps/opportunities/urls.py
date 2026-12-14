from django.urls import path
from . import views

app_name = "opportunities"
urlpatterns = [
    path("", views.listing, name="list"),
    path("new/", views.create, name="create"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/edit/", views.edit, name="edit"),
    path("<int:pk>/requirements/", views.requirement, name="requirement"),
    path("<int:pk>/action/", views.action, name="action"),
]
