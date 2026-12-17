"""REST API views for geocoding, route generation, and checkpoint sampling."""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .checkpoints import ALLOWED_INTERVAL_MILES, generate_route_checkpoints, parse_departure_datetime
from .geocoding import GeocodingError, resolve_location, search_locations
from .services import RoutingServiceError, generate_alternative_routes

logger = logging.getLogger(__name__)


class LocationInputSerializer(serializers.Serializer):
    query = serializers.CharField(required=False, allow_blank=True)
    lat = serializers.FloatField(required=False, min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(required=False, min_value=-180.0, max_value=180.0)
    label = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        has_coords = attrs.get("lat") is not None and attrs.get("lon") is not None
        has_query = bool((attrs.get("query") or "").strip())
        if not has_coords and not has_query:
            raise serializers.ValidationError(
                "Provide either a location 'query' string or both 'lat' and 'lon'."
            )
        return attrs


class RouteGenerationSerializer(serializers.Serializer):
    origin = LocationInputSerializer()
    destination = LocationInputSerializer()
    departure_datetime = serializers.CharField()

    def validate_departure_datetime(self, value: str) -> str:
        try:
            parse_departure_datetime(value)
        except ValueError as exc:
            raise serializers.ValidationError(
                "departure_datetime must be a valid ISO-8601 date/time."
            ) from exc
        return value


class CheckpointGenerationSerializer(serializers.Serializer):
    geometry = serializers.ListField(
        child=serializers.ListField(child=serializers.FloatField(), min_length=2, max_length=2),
        min_length=2,
    )
    interval_miles = serializers.ChoiceField(choices=ALLOWED_INTERVAL_MILES)
    duration_minutes = serializers.FloatField(min_value=0.0)
    distance_miles = serializers.FloatField(required=False, min_value=0.01)
    departure_datetime = serializers.CharField()
    origin_label = serializers.CharField(required=False, default="Origin")
    destination_label = serializers.CharField(required=False, default="Destination")

    def validate_departure_datetime(self, value: str) -> str:
        try:
            parse_departure_datetime(value)
        except ValueError as exc:
            raise serializers.ValidationError(
                "departure_datetime must be a valid ISO-8601 date/time."
            ) from exc
        return value


def resolve_location_input(loc_data: dict[str, Any]) -> dict[str, Any]:
    """Resolve either explicit coordinates or a text query into a normalized location dict."""
    if loc_data.get("lat") is not None and loc_data.get("lon") is not None:
        label = (loc_data.get("label") or loc_data.get("query") or "").strip()
        if not label:
            label = f"{loc_data['lat']:.4f}, {loc_data['lon']:.4f}"
        return {
            "lat": float(loc_data["lat"]),
            "lon": float(loc_data["lon"]),
            "short_name": label,
            "display_name": label,
        }
    return resolve_location(loc_data["query"])


class GeocodeSearchView(APIView):
    """GET /api/routing/geocode/?q=...&limit=5"""

    def get(self, request):
        query = request.query_params.get("q", "")
        limit_raw = request.query_params.get("limit", "5")
        try:
            limit = int(limit_raw)
        except ValueError:
            return Response(
                {"error": "limit must be an integer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            results = search_locations(query=query, limit=limit)
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)

        return Response({"query": query, "results": results}, status=status.HTTP_200_OK)


class GenerateRoutesView(APIView):
    """POST /api/routing/routes/"""

    def post(self, request):
        serializer = RouteGenerationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid route request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        try:
            origin = resolve_location_input(data["origin"])
            destination = resolve_location_input(data["destination"])
            departure_dt = parse_departure_datetime(data["departure_datetime"])
            result = generate_alternative_routes(origin, destination, departure_dt)
        except GeocodingError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)
        except RoutingServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)

        return Response(
            {
                "origin": origin,
                "destination": destination,
                "departure_datetime": departure_dt.isoformat(),
                **result,
            },
            status=status.HTTP_200_OK,
        )


class GenerateCheckpointsView(APIView):
    """POST /api/routing/checkpoints/"""

    def post(self, request):
        serializer = CheckpointGenerationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid checkpoint request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        departure_dt = parse_departure_datetime(data["departure_datetime"])
        try:
            checkpoints = generate_route_checkpoints(
                points_lat_lon=data["geometry"],
                interval_miles=data["interval_miles"],
                total_duration_minutes=data["duration_minutes"],
                departure_dt=departure_dt,
                route_distance_miles=data.get("distance_miles"),
                origin_label=data["origin_label"],
                destination_label=data["destination_label"],
            )
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {"count": len(checkpoints), "checkpoints": checkpoints},
            status=status.HTTP_200_OK,
        )
