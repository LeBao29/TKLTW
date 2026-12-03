from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.AdminOverviewView.as_view(), name="overview"),
    path("statistics/", views.SystemStatisticsView.as_view(), name="statistics"),
    path("statistics/export/", views.ExportStatisticsView.as_view(), name="export-statistics"),
]
