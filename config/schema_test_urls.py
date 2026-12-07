from django.urls import include, path
from .test_urls import urlpatterns as base_patterns
urlpatterns = [*base_patterns, path('moderation/', include('apps.moderation.urls')), path('manage/dashboard/', include('apps.dashboard.urls'))]
