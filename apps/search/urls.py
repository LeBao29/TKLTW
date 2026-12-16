from django.urls import path

from . import views


app_name = "search"

urlpatterns = [
    path("favorites/<int:pk>/", views.favorite_update, name="favorite-update"),
    path(
        "",
        views.opportunity_search,
        name="opportunity_search",
    ),
]