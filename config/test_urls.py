
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView


urlpatterns = [
    path(
        "",
        RedirectView.as_view(
            pattern_name="search:opportunity_search",
            permanent=False,
        ),
    ),
    path("admin/", admin.site.urls),
    path("opportunities/", include("apps.search.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("manage/accounts/", include("apps.accounts.admin_urls")),
    path("manage/catalogs/", include("apps.catalogs.urls")),
    path("student/", include("apps.students.urls")),
    path("applications/", include("apps.applications.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("messaging/", include("apps.messaging.urls")),
    path("interviews/", include("apps.interviews.urls")),
    path("progress/", include("apps.progress.urls")),
    path("", include("apps.companies.urls")),
]