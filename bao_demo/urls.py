from django.urls import path
from . import views
urlpatterns = [path("", views.schedule, name="bao_schedule"), path("save/", views.save, name="bao_save"), path("remove/", views.remove, name="bao_remove")]
