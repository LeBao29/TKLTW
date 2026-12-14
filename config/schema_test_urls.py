from django.urls import include, path
from core.profile_media import student_avatar, company_logo
from apps.search.views import public_home
from .test_urls import urlpatterns as base_patterns
urlpatterns = [path('', public_home, name='public-home'), *base_patterns, path('profile-images/student/<int:pk>/', student_avatar, name='student-avatar'), path('profile-images/company/<int:pk>/', company_logo, name='company-logo'), path('manage/catalogs/', include('apps.catalogs.urls')), path('student/', include('apps.students.urls')), path('', include('apps.companies.urls')), path('moderation/', include('apps.moderation.urls')), path('manage/dashboard/', include('apps.dashboard.urls'))]

urlpatterns += [path("",include("apps.schedules.urls")),path("matching/",include("apps.matching.urls"))]

urlpatterns += [path("employer/opportunities/", include("apps.opportunities.urls"))]

urlpatterns += [
    path("applications/", include("apps.applications.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("messaging/", include("apps.messaging.urls")),
    path("interviews/", include("apps.interviews.urls")),
    path("progress/", include("apps.progress.urls")),
]
