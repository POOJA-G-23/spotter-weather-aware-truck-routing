from django.urls import path

from .views import GenerateCheckpointsView, GenerateRoutesView, GeocodeSearchView

urlpatterns = [
    path("routing/geocode/", GeocodeSearchView.as_view(), name="geocode-search"),
    path("routing/routes/", GenerateRoutesView.as_view(), name="generate-routes"),
    path("routing/checkpoints/", GenerateCheckpointsView.as_view(), name="generate-checkpoints"),
]
