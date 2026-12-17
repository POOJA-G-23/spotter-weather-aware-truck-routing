"""REST API views for route comparison, recommendation, and complete route analysis."""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from risk_engine.classifier import BOUNDARY_CONVENTION_DOC
from routing.checkpoints import ALLOWED_INTERVAL_MILES, parse_departure_datetime
from routing.geocoding import GeocodingError
from routing.services import RoutingServiceError, generate_alternative_routes
from routing.views import LocationInputSerializer, resolve_location_input
from weather.services import WeatherServiceError

from .engine import aggregate_route_risk, analyze_routes_complete, recommend_best_route

logger = logging.getLogger(__name__)


class CompleteAnalysisSerializer(serializers.Serializer):
    origin = LocationInputSerializer()
    destination = LocationInputSerializer()
    departure_date = serializers.DateField(required=False)
    departure_time = serializers.TimeField(required=False)
    departure_datetime = serializers.CharField(required=False)
    load_weight_lb = serializers.FloatField(min_value=0.0, max_value=200000.0)
    checkpoint_interval_miles = serializers.ChoiceField(choices=ALLOWED_INTERVAL_MILES)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        dep_iso = attrs.get("departure_datetime")
        dep_date = attrs.get("departure_date")
        dep_time = attrs.get("departure_time")

        if dep_iso:
            try:
                parsed = parse_departure_datetime(dep_iso)
            except ValueError as exc:
                raise serializers.ValidationError(
                    {"departure_datetime": "Must be a valid ISO-8601 date/time."}
                ) from exc
            attrs["parsed_departure_dt"] = parsed
        elif dep_date is not None and dep_time is not None:
            combined = f"{dep_date.isoformat()}T{dep_time.isoformat()}"
            attrs["parsed_departure_dt"] = parse_departure_datetime(combined)
        else:
            raise serializers.ValidationError(
                "Provide either 'departure_datetime' or both 'departure_date' and 'departure_time'."
            )
        return attrs


class CompareRoutesSerializer(serializers.Serializer):
    routes = serializers.ListField(min_length=1, max_length=5)


class RouteCompareView(APIView):
    """POST /api/recommendations/compare/"""

    def post(self, request):
        serializer = CompareRoutesSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid comparison payload.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        analyzed_routes: list[dict[str, Any]] = []
        for idx, r in enumerate(serializer.validated_data["routes"]):
            if "metrics" in r:
                analyzed_routes.append(r)
            elif "checkpoints" in r:
                metrics = aggregate_route_risk(r, r["checkpoints"])
                analyzed_routes.append({**r, "metrics": metrics})
            else:
                return Response(
                    {"error": f"Route at index {idx} must include 'metrics' or 'checkpoints'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        recommendation = recommend_best_route(analyzed_routes)
        return Response(
            {"routes": analyzed_routes, "recommendation": recommendation},
            status=status.HTTP_200_OK,
        )


class CompleteRouteAnalysisView(APIView):
    """POST /api/recommendations/analyze/"""

    def post(self, request):
        serializer = CompleteAnalysisSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Validation failed.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        departure_dt = data["parsed_departure_dt"]

        try:
            origin = resolve_location_input(data["origin"])
            destination = resolve_location_input(data["destination"])
            route_result = generate_alternative_routes(origin, destination, departure_dt)
            analysis = analyze_routes_complete(
                routes=route_result["routes"],
                departure_dt=departure_dt,
                load_weight_lb=data["load_weight_lb"],
                interval_miles=int(data["checkpoint_interval_miles"]),
                origin_label=origin["short_name"],
                destination_label=destination["short_name"],
            )
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)
        except RoutingServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)
        except WeatherServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "query": {
                    "origin": origin,
                    "destination": destination,
                    "departure_datetime": departure_dt.isoformat(),
                    "load_weight_lb": data["load_weight_lb"],
                    "checkpoint_interval_miles": int(data["checkpoint_interval_miles"]),
                },
                "routing_meta": {
                    "requested_count": route_result["requested_count"],
                    "returned_count": route_result["returned_count"],
                    "warnings": route_result["warnings"],
                },
                "risk_rules": BOUNDARY_CONVENTION_DOC,
                **analysis,
            },
            status=status.HTTP_200_OK,
        )
