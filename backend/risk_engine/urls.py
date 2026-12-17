from django.urls import path

from .views import RiskClassifyView, RiskRulesView

urlpatterns = [
    path("risk/classify/", RiskClassifyView.as_view(), name="risk-classify"),
    path("risk/rules/", RiskRulesView.as_view(), name="risk-rules"),
]
