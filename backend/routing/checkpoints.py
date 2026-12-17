"""Geometry distance utilities and checkpoint sampling along a route."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

EARTH_RADIUS_MILES = 3958.7613
ALLOWED_INTERVAL_MILES = (10, 25, 50)


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in statute miles between two (lat, lon) coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_MILES * c


def cumulative_polyline_distances(points_lat_lon: list[list[float]]) -> list[float]:
    """Return cumulative distance in miles for each vertex in [[lat, lon], ...]."""
    if not points_lat_lon:
        return []
    distances = [0.0]
    for idx in range(1, len(points_lat_lon)):
        prev_lat, prev_lon = points_lat_lon[idx - 1]
        cur_lat, cur_lon = points_lat_lon[idx]
        seg = haversine_miles(prev_lat, prev_lon, cur_lat, cur_lon)
        distances.append(distances[-1] + seg)
    return distances


def _interpolate_point_at_distance(
    points_lat_lon: list[list[float]],
    cum_distances: list[float],
    target_mile: float,
) -> tuple[float, float]:
    """Linearly interpolate (lat, lon) at a target cumulative distance along polyline."""
    if target_mile <= 0.0:
        return float(points_lat_lon[0][0]), float(points_lat_lon[0][1])
    total = cum_distances[-1]
    if target_mile >= total:
        return float(points_lat_lon[-1][0]), float(points_lat_lon[-1][1])

    # Binary search for segment containing target_mile
    lo = 0
    hi = len(cum_distances) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if cum_distances[mid] <= target_mile:
            lo = mid
        else:
            hi = mid

    d0 = cum_distances[lo]
    d1 = cum_distances[hi]
    span = d1 - d0
    ratio = 0.0 if span <= 1e-9 else (target_mile - d0) / span
    lat0, lon0 = points_lat_lon[lo]
    lat1, lon1 = points_lat_lon[hi]
    lat = lat0 + ratio * (lat1 - lat0)
    lon = lon0 + ratio * (lon1 - lon0)
    return round(lat, 6), round(lon, 6)


def parse_departure_datetime(departure_iso: str) -> datetime:
    """Parse an ISO-8601 departure timestamp, defaulting naive strings to UTC."""
    dt = datetime.fromisoformat(departure_iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def generate_route_checkpoints(
    points_lat_lon: list[list[float]],
    interval_miles: int,
    total_duration_minutes: float,
    departure_dt: datetime,
    route_distance_miles: float | None = None,
    origin_label: str = "Origin",
    destination_label: str = "Destination",
) -> list[dict[str, Any]]:
    """Sample checkpoints along a route polyline at fixed mile intervals.

    Includes Mile 0 (Origin), every `interval_miles` multiple strictly inside the
    route length, and the final Destination point. Each checkpoint receives:
      - distance_from_origin_miles (scaled consistently with official route_distance_miles)
      - estimated_arrival_time (ISO-8601)
      - elapsed_minutes
      - segment_miles (Voronoi corridor span so sum(segment_miles) == total route distance)
    """
    if interval_miles not in ALLOWED_INTERVAL_MILES:
        raise ValueError(
            f"Checkpoint interval must be one of {ALLOWED_INTERVAL_MILES}, got {interval_miles}."
        )
    if len(points_lat_lon) < 2:
        raise ValueError("Route geometry must contain at least 2 coordinate pairs.")
    if total_duration_minutes < 0:
        raise ValueError("total_duration_minutes cannot be negative.")

    cum_geom = cumulative_polyline_distances(points_lat_lon)
    geom_total = cum_geom[-1]
    if geom_total <= 0:
        raise ValueError("Route geometry has zero total length.")

    effective_total = (
        float(route_distance_miles)
        if route_distance_miles is not None and route_distance_miles > 0
        else geom_total
    )
    scale_factor = geom_total / effective_total

    # Build target distances in effective route miles
    target_miles: list[float] = [0.0]
    step = float(interval_miles)
    cur = step
    while cur < effective_total - 0.5:
        target_miles.append(cur)
        cur += step
    target_miles.append(effective_total)

    checkpoints: list[dict[str, Any]] = []
    n = len(target_miles)

    for idx, dist_mi in enumerate(target_miles):
        geom_target = dist_mi * scale_factor
        lat, lon = _interpolate_point_at_distance(points_lat_lon, cum_geom, geom_target)

        fraction = dist_mi / effective_total if effective_total > 0 else 0.0
        elapsed_min = fraction * float(total_duration_minutes)
        eta_dt = departure_dt + timedelta(minutes=elapsed_min)

        # Voronoi midpoint boundaries so segment_miles sum to effective_total
        left_bound = 0.0 if idx == 0 else (target_miles[idx - 1] + dist_mi) / 2.0
        right_bound = (
            effective_total if idx == n - 1 else (dist_mi + target_miles[idx + 1]) / 2.0
        )
        segment_miles = max(0.0, right_bound - left_bound)

        if idx == 0:
            label = f"Start: {origin_label}"
        elif idx == n - 1:
            label = f"End: {destination_label}"
        else:
            label = f"Mile {dist_mi:.0f} Checkpoint"

        checkpoints.append(
            {
                "index": idx,
                "label": label,
                "lat": lat,
                "lon": lon,
                "distance_from_origin_miles": round(dist_mi, 2),
                "segment_miles": round(segment_miles, 2),
                "elapsed_minutes": round(elapsed_min, 1),
                "estimated_arrival_time": eta_dt.isoformat(),
            }
        )

    return checkpoints
