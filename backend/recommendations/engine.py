"""Route risk aggregation, lexicographic recommendation engine, and 0-48h heatmap builder."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from risk_engine.classifier import (
    RISK_COLORS,
    RISK_HIGH,
    RISK_LOW,
    RISK_MODERATE,
    RISK_NO_TRAVEL,
    RISK_RANK,
    RISK_SEVERE,
    RISK_UNKNOWN,
    evaluate_checkpoint_risk,
)
from routing.checkpoints import generate_route_checkpoints
from weather.services import fetch_hourly_forecasts_batch, match_forecast_for_timestamp


def aggregate_route_risk(
    route: dict[str, Any],
    evaluated_checkpoints: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate checkpoint risks into route-level mileage, counts, average score, and safety status."""
    miles_by_risk = {
        RISK_LOW: 0.0,
        RISK_MODERATE: 0.0,
        RISK_HIGH: 0.0,
        RISK_SEVERE: 0.0,
        RISK_NO_TRAVEL: 0.0,
        RISK_UNKNOWN: 0.0,
    }
    counts_by_risk = {
        RISK_LOW: 0,
        RISK_MODERATE: 0,
        RISK_HIGH: 0,
        RISK_SEVERE: 0,
        RISK_NO_TRAVEL: 0,
        RISK_UNKNOWN: 0,
    }

    valid_scores: list[int] = []
    highest_rank = 0
    overall_risk = RISK_LOW

    for cp in evaluated_checkpoints:
        risk_label = cp["risk"]["load_adjusted_risk"]
        seg_miles = float(cp.get("segment_miles", 0.0))
        if risk_label not in miles_by_risk:
            risk_label = RISK_UNKNOWN
        miles_by_risk[risk_label] += seg_miles
        counts_by_risk[risk_label] += 1

        score = cp["risk"].get("risk_score")
        if score is not None:
            valid_scores.append(int(score))
        rank = RISK_RANK.get(risk_label, 0)
        if rank > highest_rank:
            highest_rank = rank
            overall_risk = risk_label

    if not valid_scores and counts_by_risk[RISK_UNKNOWN] > 0:
        overall_risk = RISK_UNKNOWN
        avg_risk_score = None
    elif valid_scores:
        avg_risk_score = round(sum(valid_scores) / len(valid_scores), 3)
    else:
        avg_risk_score = 1.0

    no_travel_count = counts_by_risk[RISK_NO_TRAVEL]
    severe_miles = round(miles_by_risk[RISK_SEVERE], 2)
    high_miles = round(miles_by_risk[RISK_HIGH], 2)
    moderate_miles = round(miles_by_risk[RISK_MODERATE], 2)
    low_miles = round(miles_by_risk[RISK_LOW], 2)
    no_travel_miles = round(miles_by_risk[RISK_NO_TRAVEL], 2)
    unknown_miles = round(miles_by_risk[RISK_UNKNOWN], 2)

    has_no_travel = no_travel_count > 0
    is_safe = (
        not has_no_travel
        and counts_by_risk[RISK_UNKNOWN] == 0
        and severe_miles == 0
        and high_miles == 0
    )

    if has_no_travel:
        safety_status = "Unsafe - No Travel"
    elif counts_by_risk[RISK_UNKNOWN] == len(evaluated_checkpoints):
        safety_status = "Forecast Unavailable"
    elif severe_miles > 0:
        safety_status = "Caution - Severe Risk"
    elif high_miles > 0:
        safety_status = "Caution - High Risk"
    elif counts_by_risk[RISK_UNKNOWN] > 0:
        safety_status = "Caution - Partial Forecast"
    elif moderate_miles > 0:
        safety_status = "Acceptable - Moderate Risk"
    else:
        safety_status = "Safe - Low Risk"

    return {
        "total_distance_miles": round(float(route["distance_miles"]), 2),
        "duration_minutes": round(float(route["duration_minutes"]), 1),
        "checkpoint_count": len(evaluated_checkpoints),
        "low_risk_miles": low_miles,
        "moderate_risk_miles": moderate_miles,
        "high_risk_miles": high_miles,
        "severe_risk_miles": severe_miles,
        "no_travel_miles": no_travel_miles,
        "unknown_risk_miles": unknown_miles,
        "no_travel_checkpoints": no_travel_count,
        "severe_checkpoints": counts_by_risk[RISK_SEVERE],
        "high_checkpoints": counts_by_risk[RISK_HIGH],
        "moderate_checkpoints": counts_by_risk[RISK_MODERATE],
        "low_checkpoints": counts_by_risk[RISK_LOW],
        "unknown_checkpoints": counts_by_risk[RISK_UNKNOWN],
        "average_risk_score": avg_risk_score,
        "overall_risk": overall_risk,
        "overall_color": RISK_COLORS.get(overall_risk, RISK_COLORS[RISK_UNKNOWN]),
        "has_no_travel": has_no_travel,
        "is_safe": is_safe,
        "safety_status": safety_status,
    }


def _lexicographic_sort_key(route_metrics: dict[str, Any]) -> tuple[Any, ...]:
    """Exact lexicographic comparison key per Spotter specification.

    Priority:
      0. Operable safety gate: routes with 0 No-Travel checkpoints strictly precede routes with >= 1.
         (Among unsafe routes, fewer No-Travel checkpoints comes first.)
      1. Fewest Severe-risk miles.
      2. Fewest High-risk miles.
      3. Lowest average risk score (unknown treated conservatively as 5.0).
      4. Shortest travel time (duration_minutes).
    """
    no_travel_gate = 1 if route_metrics["has_no_travel"] else 0
    no_travel_count = int(route_metrics["no_travel_checkpoints"])
    severe_miles = round(float(route_metrics["severe_risk_miles"]), 4)
    high_miles = round(float(route_metrics["high_risk_miles"]), 4)
    avg_risk = (
        round(float(route_metrics["average_risk_score"]), 4)
        if route_metrics["average_risk_score"] is not None
        else 5.0
    )
    duration_min = round(float(route_metrics["duration_minutes"]), 4)
    return (
        no_travel_gate,
        no_travel_count,
        severe_miles,
        high_miles,
        avg_risk,
        duration_min,
    )


def recommend_best_route(analyzed_routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate all analyzed routes and select the recommended route using strict lexicographic priority."""
    if not analyzed_routes:
        raise ValueError("At least one analyzed route is required to produce a recommendation.")

    ranked = sorted(
        analyzed_routes,
        key=lambda r: _lexicographic_sort_key(r["metrics"]),
    )
    winner = ranked[0]
    winner_metrics = winner["metrics"]
    all_unsafe = all(r["metrics"]["has_no_travel"] for r in analyzed_routes)

    for idx, r in enumerate(ranked):
        r["rank"] = idx + 1
        r["is_recommended"] = r["id"] == winner["id"]

    if all_unsafe:
        headline = "No Safe Route Available Under Current Rules"
        explanation = (
            "Every alternative route contains at least one No Travel checkpoint. "
            "No route is considered safe for dispatch under the supplied weather and load rules. "
            f"{winner['name']} has the lowest exposure among unsafe options "
            f"({winner_metrics['no_travel_checkpoints']} No Travel checkpoint(s), "
            f"{winner_metrics['severe_risk_miles']} Severe miles), but travel should be delayed or rerouted."
        )
    else:
        avg_display = (
            f"{winner_metrics['average_risk_score']:.2f}"
            if winner_metrics["average_risk_score"] is not None
            else "N/A"
        )
        headline = f"Recommended: {winner['name']} ({winner['summary']})"
        explanation = (
            f"Selected by lexicographic safety priority: 0 No Travel checkpoints, "
            f"{winner_metrics['severe_risk_miles']} Severe-risk miles, "
            f"{winner_metrics['high_risk_miles']} High-risk miles, "
            f"average risk score {avg_display}, and {winner_metrics['duration_minutes']} min travel time."
        )
        if winner_metrics["unknown_checkpoints"] > 0:
            explanation += (
                f" Note: {winner_metrics['unknown_checkpoints']} checkpoint(s) lacked "
                "weather forecast coverage for the requested arrival time."
            )

    return {
        "recommended_route_id": winner["id"],
        "recommended_route_name": winner["name"],
        "all_routes_unsafe": all_unsafe,
        "recommended_route_safe": (
            not winner_metrics["has_no_travel"] and winner_metrics["unknown_checkpoints"] == 0
        ),
        "safety_status": winner_metrics["safety_status"],
        "headline": headline,
        "explanation": explanation,
        "priority_order": [
            "No Travel exclusion gate",
            "1. Fewest Severe-risk miles",
            "2. Fewest High-risk miles",
            "3. Lowest average risk score",
            "4. Shortest travel time",
        ],
    }


def build_heatmap_hours(
    routes_with_forecasts: list[tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]],
    departure_dt: datetime,
    load_weight_lb: float,
    hours_count: int = 49,
) -> dict[str, Any]:
    """Build 0..48 hour forecast heatmap snapshots across all route checkpoints."""
    hours: list[dict[str, Any]] = []
    for hour_offset in range(hours_count):
        target_dt = departure_dt + timedelta(hours=hour_offset)
        route_points: list[dict[str, Any]] = []
        any_available = False

        for route, checkpoints, series_list in routes_with_forecasts:
            pts: list[dict[str, Any]] = []
            for cp, series in zip(checkpoints, series_list):
                wx = match_forecast_for_timestamp(series, target_dt)
                risk_eval = evaluate_checkpoint_risk(
                    wind_mph=wx["wind_mph"],
                    rain_in_hr=wx["rain_in_hr"],
                    snow_in_hr=wx["snow_in_hr"],
                    load_weight_lb=load_weight_lb,
                    forecast_available=wx["forecast_available"],
                )
                if wx["forecast_available"]:
                    any_available = True
                pts.append(
                    {
                        "checkpoint_index": cp["index"],
                        "label": cp["label"],
                        "lat": cp["lat"],
                        "lon": cp["lon"],
                        "distance_miles": cp["distance_from_origin_miles"],
                        "forecast_available": wx["forecast_available"],
                        "forecast_timestamp": wx["forecast_timestamp"],
                        "wind_mph": wx["wind_mph"],
                        "rain_in_hr": wx["rain_in_hr"],
                        "snow_in_hr": wx["snow_in_hr"],
                        "temperature_f": wx["temperature_f"],
                        "weather_risk": risk_eval.weather_risk,
                        "load_adjusted_risk": risk_eval.load_adjusted_risk,
                        "risk_score": risk_eval.risk_score,
                        "color": risk_eval.color,
                        "reason": risk_eval.reason,
                    }
                )
            route_points.append(
                {
                    "route_id": route["id"],
                    "route_name": route["name"],
                    "points": pts,
                }
            )

        hours.append(
            {
                "hour_offset": hour_offset,
                "timestamp": target_dt.isoformat(),
                "forecast_available": any_available,
                "routes": route_points,
            }
        )

    return {
        "base_timestamp": departure_dt.isoformat(),
        "min_hour": 0,
        "max_hour": hours_count - 1,
        "hours": hours,
    }


def analyze_routes_complete(
    routes: list[dict[str, Any]],
    departure_dt: datetime,
    load_weight_lb: float,
    interval_miles: int,
    origin_label: str,
    destination_label: str,
) -> dict[str, Any]:
    """End-to-end analysis: checkpoints -> batched Open-Meteo -> risk + load rules -> recommendation -> 0-48h heatmap."""
    route_checkpoints: list[list[dict[str, Any]]] = []
    all_coords: list[tuple[float, float]] = []
    max_eta_dt = departure_dt + timedelta(hours=48)

    for route in routes:
        cps = generate_route_checkpoints(
            points_lat_lon=route["geometry"],
            interval_miles=interval_miles,
            total_duration_minutes=route["duration_minutes"],
            departure_dt=departure_dt,
            route_distance_miles=route["distance_miles"],
            origin_label=origin_label,
            destination_label=destination_label,
        )
        route_checkpoints.append(cps)
        for cp in cps:
            all_coords.append((cp["lat"], cp["lon"]))
            eta_dt = datetime.fromisoformat(cp["estimated_arrival_time"])
            if eta_dt > max_eta_dt:
                max_eta_dt = eta_dt

    forecast_series_all = fetch_hourly_forecasts_batch(all_coords, max_target_dt=max_eta_dt)

    analyzed_routes: list[dict[str, Any]] = []
    heatmap_inputs: list[tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]] = []
    cursor = 0

    for route, cps in zip(routes, route_checkpoints):
        count = len(cps)
        series_slice = forecast_series_all[cursor : cursor + count]
        cursor += count

        evaluated_cps: list[dict[str, Any]] = []
        for cp, series in zip(cps, series_slice):
            wx = match_forecast_for_timestamp(series, cp["estimated_arrival_time"])
            risk_eval = evaluate_checkpoint_risk(
                wind_mph=wx["wind_mph"],
                rain_in_hr=wx["rain_in_hr"],
                snow_in_hr=wx["snow_in_hr"],
                load_weight_lb=load_weight_lb,
                forecast_available=wx["forecast_available"],
            )
            evaluated_cps.append(
                {
                    **cp,
                    "weather": wx,
                    "risk": risk_eval.to_dict(),
                }
            )

        metrics = aggregate_route_risk(route, evaluated_cps)
        analyzed_routes.append(
            {
                **route,
                "checkpoints": evaluated_cps,
                "metrics": metrics,
            }
        )
        heatmap_inputs.append((route, evaluated_cps, series_slice))

    recommendation = recommend_best_route(analyzed_routes)
    heatmap = build_heatmap_hours(
        routes_with_forecasts=heatmap_inputs,
        departure_dt=departure_dt,
        load_weight_lb=load_weight_lb,
        hours_count=49,
    )

    return {
        "routes": analyzed_routes,
        "recommendation": recommendation,
        "heatmap": heatmap,
    }
