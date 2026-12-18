from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.OverviewView.as_view(), name="overview"),
    path("statistics/", views.TrendsStatisticsView.as_view(), name="trends"),
    path("statistics/users/", views.UsersStatisticsView.as_view(), name="users"),
    path("statistics/opportunities/", views.OpportunitiesStatisticsView.as_view(), name="opportunities"),
    path("statistics/applications/", views.ApplicationsStatisticsView.as_view(), name="applications"),
    path("statistics/export/<slug:report>/<slug:fmt>/", views.ExportView.as_view(), name="export"),
]
