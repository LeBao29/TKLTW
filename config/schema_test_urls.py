from django.urls import include, path
from .test_urls import urlpatterns as base_patterns
urlpatterns = [*base_patterns, path('manage/catalogs/', include('apps.catalogs.urls')), path('student/', include('apps.students.urls')), path('', include('apps.companies.urls')), path('moderation/', include('apps.moderation.urls')), path('manage/dashboard/', include('apps.dashboard.urls'))]
