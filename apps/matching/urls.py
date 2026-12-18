from django.urls import path
from .views import feedback
app_name="matching"
urlpatterns=[path("feedback/<int:pk>/",feedback,name="feedback")]
