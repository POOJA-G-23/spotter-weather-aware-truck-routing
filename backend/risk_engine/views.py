"""REST API views for weather risk classification and threshold inspection."""

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .classifier import BOUNDARY_CONVENTION_DOC, evaluate_checkpoint_risk


class RiskClassificationSerializer(serializers.Serializer):
    wind_mph = serializers.FloatField(required=False, allow_null=True, min_value=0.0)
    rain_in_hr = serializers.FloatField(required=False, allow_null=True, min_value=0.0)
    snow_in_hr = serializers.FloatField(required=False, allow_null=True, min_value=0.0)
    load_weight_lb = serializers.FloatField(min_value=0.0, max_value=200000.0)
    forecast_available = serializers.BooleanField(required=False, default=True)


class RiskClassifyView(APIView):
    """POST /api/risk/classify/"""

    def post(self, request):
        serializer = RiskClassificationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid risk classification input.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        d = serializer.validated_data
        evaluation = evaluate_checkpoint_risk(
            wind_mph=d.get("wind_mph"),
            rain_in_hr=d.get("rain_in_hr"),
            snow_in_hr=d.get("snow_in_hr"),
            load_weight_lb=d["load_weight_lb"],
            forecast_available=d["forecast_available"],
        )
        return Response(evaluation.to_dict(), status=status.HTTP_200_OK)


class RiskRulesView(APIView):
    """GET /api/risk/rules/"""

    def get(self, request):
        return Response(
            {
                "thresholds": BOUNDARY_CONVENTION_DOC,
                "load_rules": [
                    "Wind >= 55 mph -> No Travel for any load.",
                    "Wind 45-54 mph AND load > 30,000 lb -> No Travel.",
                    "Wind 35-44 mph AND load > 40,000 lb -> Severe.",
                ],
            },
            status=status.HTTP_200_OK,
        )
