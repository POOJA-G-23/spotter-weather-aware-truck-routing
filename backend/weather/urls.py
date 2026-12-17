from django.urls import path

from .views import WeatherForecastView, WeatherHeatmapView

urlpatterns = [
    path("weather/forecast/", WeatherForecastView.as_view(), name="weather-forecast"),
    path("weather/heatmap/", WeatherHeatmapView.as_view(), name="weather-heatmap"),
]
