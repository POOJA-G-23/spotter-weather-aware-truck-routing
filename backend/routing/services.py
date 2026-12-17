"""Route generation service using OpenRouteService (driving-hgv) with transparent fallback."""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta
from typing import Any

import requests
from django.conf import settings

from .checkpoints import haversine_miles

logger = logging.getLogger(__name__)

METERS_PER_MILE = 1609.344
ORS_ALTERNATIVE_MAX_METERS = 100_000.0


class RoutingServiceError(Exception):
    """Raised when no valid routes can be retrieved from routing providers."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _extract_ors_summary(feature: dict[str, Any]) -> str:
    props = feature.get("properties") or {}
    segments = props.get("segments") or []
    road_names: list[str] = []
    for seg in segments:
        for step in seg.get("steps") or []:
            name = (step.get("name") or "").strip()
            if name and name != "-" and name not in road_names:
                road_names.append(name)
            if len(road_names) >= 4:
                break
        if len(road_names) >= 4:
            break
    if road_names:
        return "via " + ", ".join(road_names[:3])
    return "Primary HGV Corridor"


def _signature_from_coords(coords_lat_lon: list[list[float]]) -> tuple[tuple[float, float], ...]:
    """Sample 9 points along geometry to detect duplicate routes accurately."""
    if not coords_lat_lon:
        return tuple()
    n = len(coords_lat_lon)
    indices = [min(n - 1, int(round(i * (n - 1) / 8))) for i in range(9)]
    return tuple((round(coords_lat_lon[i][0], 2), round(coords_lat_lon[i][1], 2)) for i in indices)


def _are_routes_distinct(
    existing: list[dict[str, Any]],
    candidate_coords: list[list[float]],
    candidate_distance_miles: float,
) -> bool:
    """Return True if candidate route differs meaningfully from all already-collected routes."""
    cand_sig = _signature_from_coords(candidate_coords)
    for route in existing:
        existing_sig = _signature_from_coords(route["geometry"])
        # Check how many sampled corridor points are within ~1.5 miles of the existing route
        close_points = 0
        for (lat_a, lon_a), (lat_b, lon_b) in zip(cand_sig, existing_sig):
            if haversine_miles(lat_a, lon_a, lat_b, lon_b) < 1.5:
                close_points += 1
        dist_diff = abs(route["distance_miles"] - candidate_distance_miles)
        if close_points >= 8 and dist_diff < 1.0:
            return False
    return True


def _normalize_route_record(
    route_index: int,
    coords_lat_lon: list[list[float]],
    distance_meters: float,
    duration_seconds: float,
    summary: str,
    provider: str,
    departure_dt: datetime,
    route_label: str | None = None,
) -> dict[str, Any]:
    distance_miles = round(distance_meters / METERS_PER_MILE, 2)
    duration_minutes = round(duration_seconds / 60.0, 1)
    eta_dt = departure_dt + timedelta(seconds=duration_seconds)
    return {
        "id": f"route-{route_index + 1}",
        "name": route_label or f"Route {route_index + 1}",
        "summary": summary,
        "provider": provider,
        "distance_miles": distance_miles,
        "duration_minutes": duration_minutes,
        "estimated_arrival_time": eta_dt.isoformat(),
        "geometry": coords_lat_lon,
    }


def _ors_directions_url() -> str:
    """Build the OpenRouteService v2 driving-hgv GeoJSON URL cleanly."""
    base = settings.ORS_BASE_URL.rstrip("/")
    if base.endswith("/v2"):
        return f"{base}/directions/driving-hgv/geojson"
    return f"{base}/v2/directions/driving-hgv/geojson"


def _call_ors_directions(
    coordinates_lon_lat: list[list[float]],
    payload_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a single POST call to OpenRouteService driving-hgv GeoJSON endpoint."""
    url = _ors_directions_url()
    headers = {
        "Authorization": settings.ORS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json, application/geo+json",
    }
    body: dict[str, Any] = {
        "coordinates": coordinates_lon_lat,
        "instructions": True,
        "geometry_simplify": False,
    }
    if payload_extra:
        body.update(payload_extra)

    resp = requests.post(
        url,
        json=body,
        headers=headers,
        timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
    )
    if resp.status_code == 401 or resp.status_code == 403:
        raise RoutingServiceError(
            "OpenRouteService API key is invalid or unauthorized.",
            status_code=502,
        )
    if resp.status_code == 429:
        raise RoutingServiceError(
            "OpenRouteService rate limit exceeded. Please wait and retry.",
            status_code=429,
        )
    if resp.status_code >= 400:
        detail = ""
        try:
            detail = resp.json().get("error", {}).get("message", resp.text[:200])
        except ValueError:
            detail = resp.text[:200]
        raise requests.HTTPError(f"ORS HTTP {resp.status_code}: {detail}", response=resp)

    return resp.json()


def _parse_ors_features(
    geojson: dict[str, Any],
    departure_dt: datetime,
    existing: list[dict[str, Any]],
    provider_label: str,
) -> list[dict[str, Any]]:
    added: list[dict[str, Any]] = []
    for feat in geojson.get("features") or []:
        geom = (feat.get("geometry") or {}).get("coordinates") or []
        if len(geom) < 2:
            continue
        coords_lat_lon = [[round(float(pt[1]), 6), round(float(pt[0]), 6)] for pt in geom]
        summary_props = (feat.get("properties") or {}).get("summary") or {}
        dist_m = float(summary_props.get("distance", 0.0))
        dur_s = float(summary_props.get("duration", 0.0))
        if dist_m <= 0:
            continue
        dist_mi = dist_m / METERS_PER_MILE
        if not _are_routes_distinct(existing + added, coords_lat_lon, dist_mi):
            continue
        idx = len(existing) + len(added)
        summary = _extract_ors_summary(feat)
        added.append(
            _normalize_route_record(
                route_index=idx,
                coords_lat_lon=coords_lat_lon,
                distance_meters=dist_m,
                duration_seconds=dur_s,
                summary=summary,
                provider=provider_label,
                departure_dt=departure_dt,
            )
        )
    return added


def _perpendicular_waypoints(
    origin: dict[str, float],
    destination: dict[str, float],
    offset_fraction: float = 0.14,
) -> list[list[float]]:
    """Compute two symmetric perpendicular corridor via-points to query real alternative HGV corridors."""
    lat1, lon1 = origin["lat"], origin["lon"]
    lat2, lon2 = destination["lat"], destination["lon"]
    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    cos_lat = max(0.2, math.cos(math.radians(mid_lat)))
    dx = (lon2 - lon1) * cos_lat
    dy = lat2 - lat1
    norm = math.hypot(dx, dy)
    if norm < 1e-6:
        return []

    perp_lat = (-dx / norm) * (norm * offset_fraction)
    perp_lon = (dy / norm) * (norm * offset_fraction) / cos_lat
    return [
        [round(mid_lon + perp_lon, 6), round(mid_lat + perp_lat, 6)],
        [round(mid_lon - perp_lon, 6), round(mid_lat - perp_lat, 6)],
    ]


def _parse_osrm_routes(
    data: dict[str, Any],
    departure_dt: datetime,
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if data.get("code") != "Ok":
        return []
    added: list[dict[str, Any]] = []
    for route in data.get("routes") or []:
        geom = (route.get("geometry") or {}).get("coordinates") or []
        if len(geom) < 2:
            continue
        coords_lat_lon = [[round(float(pt[1]), 6), round(float(pt[0]), 6)] for pt in geom]
        dist_m = float(route.get("distance", 0.0))
        dur_s = float(route.get("duration", 0.0))
        if dist_m <= 0:
            continue
        dist_mi = dist_m / METERS_PER_MILE
        if not _are_routes_distinct(existing + added, coords_lat_lon, dist_mi):
            continue

        road_names: list[str] = []
        for leg in route.get("legs") or []:
            leg_summary = (leg.get("summary") or "").strip()
            if leg_summary and leg_summary not in road_names:
                road_names.append(leg_summary)
        summary = "via " + ", ".join(road_names[:3]) if road_names else "Alternative Driving Corridor"

        idx = len(existing) + len(added)
        added.append(
            _normalize_route_record(
                route_index=idx,
                coords_lat_lon=coords_lat_lon,
                distance_meters=dist_m,
                duration_seconds=dur_s,
                summary=summary,
                provider="OSRM (OpenStreetMap)",
                departure_dt=departure_dt,
            )
        )
        if len(existing) + len(added) >= 3:
            break
    return added


def _fetch_osrm_alternatives(
    origin: dict[str, float],
    destination: dict[str, float],
    departure_dt: datetime,
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Fetch real alternative driving routes from OSRM public API."""
    url = (
        f"{settings.OSRM_BASE_URL}/route/v1/driving/"
        f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
    )
    params = {
        "alternatives": 3,
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
    }
    resp = requests.get(
        url,
        params=params,
        timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    added = _parse_osrm_routes(resp.json(), departure_dt, existing)

    if len(existing) + len(added) < 3:
        for via_lon, via_lat in _perpendicular_waypoints(origin, destination, offset_fraction=0.14):
            if len(existing) + len(added) >= 3:
                break
            via_url = (
                f"{settings.OSRM_BASE_URL}/route/v1/driving/"
                f"{origin['lon']},{origin['lat']};{via_lon},{via_lat};{destination['lon']},{destination['lat']}"
            )
            try:
                via_resp = requests.get(
                    via_url,
                    params={
                        "overview": "full",
                        "geometries": "geojson",
                        "steps": "true",
                    },
                    timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
                )
                via_resp.raise_for_status()
                added.extend(_parse_osrm_routes(via_resp.json(), departure_dt, existing + added))
            except requests.RequestException as exc:
                logger.warning("OSRM via-waypoint query failed: %s", exc)

    return added


def generate_alternative_routes(
    origin: dict[str, float],
    destination: dict[str, float],
    departure_dt: datetime,
) -> dict[str, Any]:
    """Generate up to 3 distinct real driving routes between origin and destination.

    Priority:
      1. OpenRouteService (driving-hgv) with `alternative_routes` (when <= ~60 mi / 100 km).
      2. OpenRouteService (driving-hgv) preference/avoidance & corridor queries for longer routes.
      3. OSRM `alternatives=3` fallback (if enabled) when ORS key is missing or ORS yields < 3 routes.

    Never fabricates routes; reports limitations transparently in `warnings`.
    """
    straight_miles = haversine_miles(
        origin["lat"], origin["lon"], destination["lat"], destination["lon"]
    )
    if straight_miles < 0.25:
        raise RoutingServiceError(
            "Origin and destination are too close (< 0.25 miles) to generate meaningful routes.",
            status_code=400,
        )

    routes: list[dict[str, Any]] = []
    warnings: list[str] = []

    coords = [
        [origin["lon"], origin["lat"]],
        [destination["lon"], destination["lat"]],
    ]

    ors_key_present = bool(settings.ORS_API_KEY) and (
        settings.ORS_API_KEY != "your_openrouteservice_api_key_here"
    )

    if ors_key_present:
        approx_meters = straight_miles * METERS_PER_MILE * 1.25
        try:
            if approx_meters <= ORS_ALTERNATIVE_MAX_METERS * 0.9:
                geojson = _call_ors_directions(
                    coords,
                    {
                        "alternative_routes": {
                            "target_count": 3,
                            "weight_factor": 1.6,
                            "share_factor": 0.65,
                        }
                    },
                )
                routes.extend(
                    _parse_ors_features(
                        geojson, departure_dt, routes, "OpenRouteService (driving-hgv)"
                    )
                )
        except requests.HTTPError as exc:
            logger.info("ORS alternative_routes query fell back to single queries: %s", exc)
        except requests.RequestException as exc:
            logger.warning("ORS alternative_routes network error: %s", exc)

        # For routes > 100km (or if ORS alternative_routes returned < 3), try distinct ORS variants
        ors_variants: list[dict[str, Any]] = [
            {"preference": "recommended"},
            {"preference": "shortest"},
            {"preference": "recommended", "options": {"avoid_features": ["tollways"]}},
        ]
        for variant in ors_variants:
            if len(routes) >= 3:
                break
            try:
                geojson = _call_ors_directions(coords, variant)
                routes.extend(
                    _parse_ors_features(
                        geojson, departure_dt, routes, "OpenRouteService (driving-hgv)"
                    )
                )
            except (requests.HTTPError, requests.RequestException) as exc:
                logger.warning("ORS variant %s failed: %s", variant, exc)

        # If ORS still has < 3 distinct routes on long trips, query corridor via-waypoints via ORS
        if len(routes) < 3:
            for via_pt in _perpendicular_waypoints(origin, destination, offset_fraction=0.14):
                if len(routes) >= 3:
                    break
                try:
                    via_coords = [coords[0], via_pt, coords[1]]
                    geojson = _call_ors_directions(via_coords, {"preference": "recommended"})
                    routes.extend(
                        _parse_ors_features(
                            geojson, departure_dt, routes, "OpenRouteService (driving-hgv)"
                        )
                    )
                except (requests.HTTPError, requests.RequestException) as exc:
                    logger.warning("ORS via-point query failed: %s", exc)
    else:
        warnings.append(
            "OpenRouteService API key (ORS_API_KEY) is not configured; using OSRM OpenStreetMap routing."
        )

    # Supplement with OSRM alternatives if enabled and still < 3 distinct routes
    if len(routes) < 3 and settings.ROUTING_ENABLE_OSRM_FALLBACK:
        try:
            osrm_routes = _fetch_osrm_alternatives(origin, destination, departure_dt, routes)
            if osrm_routes and ors_key_present and len(routes) > 0:
                warnings.append(
                    "OpenRouteService returned fewer than 3 distinct routes (100 km limit on native alternative_routes); supplemented with OSRM alternative corridors."
                )
            routes.extend(osrm_routes)
        except requests.RequestException as exc:
            logger.warning("OSRM fallback failed: %s", exc)

    if not routes:
        raise RoutingServiceError(
            "Unable to generate driving routes from OpenRouteService or OSRM. "
            "Verify your ORS_API_KEY and network connectivity.",
            status_code=502,
        )

    routes = routes[:3]
    for idx, route in enumerate(routes):
        route["id"] = f"route-{idx + 1}"
        route["name"] = f"Route {idx + 1}"

    if len(routes) < 3:
        warnings.append(
            f"The routing API returned {len(routes)} distinct driving route(s) for this corridor "
            "instead of 3. Remaining slots were not fabricated."
        )

    return {
        "routes": routes,
        "requested_count": 3,
        "returned_count": len(routes),
        "warnings": warnings,
    }
