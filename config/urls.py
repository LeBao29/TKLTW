from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),

    # Trang tìm kiếm cơ hội học việc của Minh Huy
    path("opportunities/", include("apps.search.urls")),
]
