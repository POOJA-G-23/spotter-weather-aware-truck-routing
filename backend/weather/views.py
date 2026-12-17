"""REST API views for Open-Meteo weather forecasts and corridor heatmap data."""

from __future__ import annotations

from datetime import datetime, timedelta

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from risk_engine.classifier import evaluate_checkpoint_risk
from routing.checkpoints import parse_departure_datetime

from .services import WeatherServiceError, fetch_hourly_forecasts_batch, match_forecast_for_timestamp


class WeatherPointSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    estimated_arrival_time = serializers.CharField()

    def validate_estimated_arrival_time(self, value: str) -> str:
        try:
            parse_departure_datetime(value)
        except ValueError as exc:
            raise serializers.ValidationError("Invalid ISO-8601 timestamp.") from exc
        return value


class WeatherForecastRequestSerializer(serializers.Serializer):
    points = WeatherPointSerializer(many=True, min_length=1, max_length=150)


class HeatmapPointSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    label = serializers.CharField(required=False, default="Corridor Point")
    distance_miles = serializers.FloatField(required=False, default=0.0)


class HeatmapRequestSerializer(serializers.Serializer):
    points = HeatmapPointSerializer(many=True, min_length=1, max_length=100)
    base_timestamp = serializers.CharField()
    load_weight_lb = serializers.FloatField(min_value=0.0, max_value=200000.0)
    hours = serializers.IntegerField(required=False, default=48, min_value=1, max_value=48)

    def validate_base_timestamp(self, value: str) -> str:
        try:
            parse_departure_datetime(value)
        except ValueError as exc:
            raise serializers.ValidationError("Invalid ISO-8601 base_timestamp.") from exc
        return value


class WeatherForecastView(APIView):
    """POST /api/weather/forecast/"""

    def post(self, request):
        serializer = WeatherForecastRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid weather forecast request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        points = serializer.validated_data["points"]
        coords = [(p["lat"], p["lon"]) for p in points]
        target_dts = [parse_departure_datetime(p["estimated_arrival_time"]) for p in points]
        max_dt = max(target_dts)

        try:
            series_list = fetch_hourly_forecasts_batch(coords, max_target_dt=max_dt)
        except WeatherServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)

        results = []
        for pt, target_dt, series in zip(points, target_dts, series_list):
            matched = match_forecast_for_timestamp(series, target_dt)
            results.append(
                {
                    "lat": pt["lat"],
                    "lon": pt["lon"],
                    "estimated_arrival_time": target_dt.isoformat(),
                    **matched,
                }
            )

        return Response({"forecasts": results}, status=status.HTTP_200_OK)


class WeatherHeatmapView(APIView):
    """POST /api/weather/heatmap/"""

    def post(self, request):
        serializer = HeatmapRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid heatmap request.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        points = data["points"]
        base_dt = parse_departure_datetime(data["base_timestamp"])
        hours_count = data["hours"] + 1
        max_dt = base_dt + timedelta(hours=data["hours"])
        coords = [(p["lat"], p["lon"]) for p in points]

        try:
            series_list = fetch_hourly_forecasts_batch(coords, max_target_dt=max_dt)
        except WeatherServiceError as exc:
            return Response({"error": str(exc)}, status=exc.status_code)

        hourly_frames = []
        for hour_offset in range(hours_count):
            target_dt = base_dt + timedelta(hours=hour_offset)
            frame_points = []
            any_available = False
            for idx, (pt, series) in enumerate(zip(points, series_list)):
                wx = match_forecast_for_timestamp(series, target_dt)
                risk_eval = evaluate_checkpoint_risk(
                    wind_mph=wx["wind_mph"],
                    rain_in_hr=wx["rain_in_hr"],
                    snow_in_hr=wx["snow_in_hr"],
                    load_weight_lb=data["load_weight_lb"],
                    forecast_available=wx["forecast_available"],
                )
                if wx["forecast_available"]:
                    any_available = True
                frame_points.append(
                    {
                        "index": idx,
                        "label": pt["label"],
                        "lat": pt["lat"],
                        "lon": pt["lon"],
                        "distance_miles": pt["distance_miles"],
                        **wx,
                        **risk_eval.to_dict(),
                    }
                )
            hourly_frames.append(
                {
                    "hour_offset": hour_offset,
                    "timestamp": target_dt.isoformat(),
                    "forecast_available": any_available,
                    "points": frame_points,
                }
            )

        return Response(
            {
                "base_timestamp": base_dt.isoformat(),
                "min_hour": 0,
                "max_hour": data["hours"],
                "frames": hourly_frames,
            },
            status=status.HTTP_200_OK,
        )
