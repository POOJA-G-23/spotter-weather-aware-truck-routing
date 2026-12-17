"""URL configuration for Spotter Weather-Aware Truck Routing System."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(request):
    return JsonResponse({"status": "ok", "service": "spotter-weather-aware-truck-routing"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/", include("routing.urls")),
    path("api/", include("weather.urls")),
    path("api/", include("risk_engine.urls")),
    path("api/", include("recommendations.urls")),
]
