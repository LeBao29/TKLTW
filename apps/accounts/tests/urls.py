from django.apps import apps
from django.urls import include, path

urlpatterns = [
    path("accounts/", include("apps.accounts.urls")),
    path("manage/accounts/", include("apps.accounts.admin_urls")),
]
if apps.is_installed("apps.moderation"):
    urlpatterns.append(path("moderation/", include("apps.moderation.urls")))
if apps.is_installed("apps.dashboard"):
    urlpatterns.append(path("manage/dashboard/", include("apps.dashboard.urls")))
