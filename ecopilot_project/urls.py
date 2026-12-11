"""Root URL configuration for Eco-Pilot AI."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("sustainability.api_urls")),
    path("", include("sustainability.urls")),
]
