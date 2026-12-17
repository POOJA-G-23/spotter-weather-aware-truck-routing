from django.urls import path

from .views import CompleteRouteAnalysisView, RouteCompareView

urlpatterns = [
    path("recommendations/compare/", RouteCompareView.as_view(), name="compare-routes"),
    path("recommendations/analyze/", CompleteRouteAnalysisView.as_view(), name="analyze-routes"),
]
