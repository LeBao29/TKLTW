from django.urls import path
from . import views
from .sample import download_sample
app_name="schedules"
urlpatterns=[path("student/schedule/",views.schedule,name="student"),path("student/schedule/remove/<str:kind>/<int:pk>/",views.remove,name="remove"),path("employer/schedule/",views.employer,name="employer")]

urlpatterns += [path("student/schedule/sample.xlsx",download_sample,name="sample")]
