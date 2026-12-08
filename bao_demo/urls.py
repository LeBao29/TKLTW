from django.urls import path
from . import views
urlpatterns = [path("", views.schedule, name="bao_schedule"), path("save/", views.save, name="bao_save"), path("remove/", views.remove, name="bao_remove")]

from . import extra_views as extra
urlpatterns += [path("preference/",extra.preference,name="bao_preference"),path("edit/<int:index>/",extra.edit,name="bao_edit"),path("shifts/",extra.shifts,name="bao_shifts"),path("shifts/<int:index>/remove/",extra.remove_shift),path("import/",extra.upload),path("import/confirm/",extra.confirm),path("comparison/",extra.comparison)]
