from django.urls import path
from . import views
app_name="schedules"
urlpatterns=[path("student/schedule/",views.schedule,name="student"),path("student/schedule/remove/<str:kind>/<int:pk>/",views.remove,name="remove"),path("employer/schedule/",views.employer,name="employer")]
