"""OpenStreetMap Nominatim geocoding service with caching, rate-limit handling, and Photon fallback."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class GeocodingError(Exception):
    """Raised when geocoding fails due to upstream error or no match."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


_LOCK = threading.Lock()
_LAST_REQUEST_TS = 0.0
_CACHE: dict[tuple[str, int], tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SECONDS = 300.0


def _respect_rate_limit() -> None:
    """Respect Nominatim's 1 request/second fair-use guideline."""
    global _LAST_REQUEST_TS
    with _LOCK:
        now = time.monotonic()
        elapsed = now - _LAST_REQUEST_TS
        if elapsed < 1.05:
            time.sleep(1.05 - elapsed)
        _LAST_REQUEST_TS = time.monotonic()


def _nominatim_user_agent() -> str:
    ua = (getattr(settings, "NOMINATIM_USER_AGENT", "") or "").strip()
    if not ua or "example.com" in ua.lower():
        return "SpotterWeatherTruckRouting/1.0 (+https://github.com/spotter-routing)"
    return ua


def _search_nominatim(cleaned: str, bounded_limit: int) -> list[dict[str, Any]]:
    _respect_rate_limit()

    url = f"{settings.NOMINATIM_BASE_URL}/search"
    headers = {
        "User-Agent": _nominatim_user_agent(),
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
    }
    params = {
        "q": cleaned,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": bounded_limit,
    }

    try:
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        logger.warning("Nominatim timeout for query=%s", cleaned)
        raise GeocodingError("Location geocoding request timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        logger.exception("Nominatim request failed for query=%s", cleaned)
        raise GeocodingError(f"Location geocoding service unavailable: {exc}", status_code=502) from exc

    if resp.status_code == 429:
        raise GeocodingError(
            "Geocoding rate limit reached. Please wait a moment and try again.",
            status_code=429,
        )
    if resp.status_code >= 400:
        raise GeocodingError(
            f"Geocoding service returned HTTP {resp.status_code}.",
            status_code=502,
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise GeocodingError("Invalid JSON response from geocoding service.", status_code=502) from exc

    results: list[dict[str, Any]] = []
    for item in payload:
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue

        addr = item.get("address") or {}
        city = (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("hamlet")
            or addr.get("county")
        )
        state = addr.get("state") or addr.get("region")
        country = addr.get("country_code", "").upper()
        short_parts = [p for p in [city, state, country] if p]
        short_name = ", ".join(short_parts) if short_parts else item.get("display_name", cleaned)

        results.append(
            {
                "display_name": item.get("display_name", short_name),
                "short_name": short_name,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "type": item.get("type"),
                "category": item.get("category"),
            }
        )
    return results


def _search_photon(cleaned: str, bounded_limit: int) -> list[dict[str, Any]]:
    """Fallback OpenStreetMap geocoder via Komoot Photon API (no API key required)."""
    photon_base = getattr(settings, "PHOTON_BASE_URL", "https://photon.komoot.io").rstrip("/")
    url = f"{photon_base}/api/"
    headers = {
        "User-Agent": _nominatim_user_agent(),
        "Accept": "application/json",
    }
    params = {
        "q": cleaned,
        "limit": bounded_limit,
        "lang": "en",
    }

    try:
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise GeocodingError("Location geocoding fallback timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        raise GeocodingError(f"Location geocoding fallback unavailable: {exc}", status_code=502) from exc

    if resp.status_code == 429:
        raise GeocodingError(
            "Geocoding rate limit reached. Please wait a moment and try again.",
            status_code=429,
        )
    if resp.status_code >= 400:
        raise GeocodingError(
            f"Geocoding fallback returned HTTP {resp.status_code}.",
            status_code=502,
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise GeocodingError("Invalid JSON response from geocoding fallback.", status_code=502) from exc

    results: list[dict[str, Any]] = []
    for feat in payload.get("features") or []:
        coords = (feat.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        try:
            lon = float(coords[0])
            lat = float(coords[1])
        except (TypeError, ValueError):
            continue

        props = feat.get("properties") or {}
        name = props.get("name") or props.get("city") or props.get("town") or props.get("county")
        state = props.get("state")
        country = (props.get("countrycode") or props.get("country") or "").upper()
        short_parts: list[str] = []
        for p in (name, state, country):
            if p and p not in short_parts:
                short_parts.append(p)
        short_name = ", ".join(short_parts) if short_parts else cleaned
        display_parts = [p for p in (props.get("name"), props.get("city"), state, props.get("country")) if p]
        display_name = ", ".join(dict.fromkeys(display_parts)) if display_parts else short_name

        results.append(
            {
                "display_name": display_name,
                "short_name": short_name,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "type": props.get("osm_value"),
                "category": props.get("osm_key"),
            }
        )
    return results


def _search_open_meteo_geocode(cleaned: str, bounded_limit: int) -> list[dict[str, Any]]:
    """Fallback geocoder via Open-Meteo Geocoding API (no API key required)."""
    base = getattr(
        settings, "OPEN_METEO_GEOCODE_BASE_URL", "https://geocoding-api.open-meteo.com"
    ).rstrip("/")
    url = f"{base}/v1/search"
    headers = {
        "User-Agent": _nominatim_user_agent(),
        "Accept": "application/json",
    }

    def _query(name_str: str, count: int) -> list[dict[str, Any]]:
        try:
            resp = requests.get(
                url,
                params={"name": name_str, "count": count, "language": "en", "format": "json"},
                headers=headers,
                timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
            )
        except requests.Timeout as exc:
            raise GeocodingError("Location geocoding fallback timed out.", status_code=504) from exc
        except requests.RequestException as exc:
            raise GeocodingError(
                f"Location geocoding fallback unavailable: {exc}", status_code=502
            ) from exc

        if resp.status_code == 429:
            raise GeocodingError(
                "Geocoding rate limit reached. Please wait a moment and try again.",
                status_code=429,
            )
        if resp.status_code >= 400:
            raise GeocodingError(
                f"Geocoding fallback returned HTTP {resp.status_code}.",
                status_code=502,
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise GeocodingError(
                "Invalid JSON response from geocoding fallback.", status_code=502
            ) from exc

        return payload.get("results") or []

    raw_results = _query(cleaned, bounded_limit)
    # If comma-qualified query (e.g., "Coimbatore, Tamil Nadu, IN") returns empty,
    # query the primary city name and filter by qualifier tokens.
    if not raw_results and "," in cleaned:
        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
        if parts:
            candidates = _query(parts[0], max(bounded_limit, 10))
            qualifiers = [p.lower() for p in parts[1:]]
            matched = []
            for item in candidates:
                haystack = " ".join(
                    str(item.get(k) or "").lower()
                    for k in ("name", "admin1", "admin2", "country", "country_code")
                )
                if all(q in haystack for q in qualifiers):
                    matched.append(item)
            raw_results = (matched or candidates)[:bounded_limit]

    results: list[dict[str, Any]] = []
    for item in raw_results[:bounded_limit]:
        try:
            lat = float(item["latitude"])
            lon = float(item["longitude"])
        except (KeyError, TypeError, ValueError):
            continue

        name = item.get("name") or cleaned
        admin1 = item.get("admin1")
        country_code = (item.get("country_code") or "").upper()
        country = item.get("country")

        short_parts: list[str] = []
        for p in (name, admin1, country_code or country):
            if p and p not in short_parts:
                short_parts.append(p)
        short_name = ", ".join(short_parts) if short_parts else cleaned

        display_parts: list[str] = []
        for p in (name, admin1, country):
            if p and p not in display_parts:
                display_parts.append(p)
        display_name = ", ".join(display_parts) if display_parts else short_name

        results.append(
            {
                "display_name": display_name,
                "short_name": short_name,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "type": item.get("feature_code"),
                "category": "place",
            }
        )
    return results


def search_locations(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search locations using OpenStreetMap Nominatim with Photon & Open-Meteo Geocoding fallbacks."""
    cleaned = (query or "").strip()
    if len(cleaned) < 2:
        raise GeocodingError("Location query must be at least 2 characters.", status_code=400)

    bounded_limit = max(1, min(int(limit), 10))
    cache_key = (cleaned.lower(), bounded_limit)
    now = time.monotonic()

    cached = _CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    try:
        results = _search_nominatim(cleaned, bounded_limit)
    except GeocodingError as nom_exc:
        logger.warning("Nominatim geocoding failed (%s); falling back to Photon", nom_exc)
        try:
            results = _search_photon(cleaned, bounded_limit)
        except GeocodingError as pho_exc:
            logger.warning(
                "Photon geocoding failed (%s); falling back to Open-Meteo Geocoding", pho_exc
            )
            results = _search_open_meteo_geocode(cleaned, bounded_limit)

    _CACHE[cache_key] = (time.monotonic(), results)
    return results


def resolve_location(query: str) -> dict[str, Any]:
    """Resolve a single location string to coordinates, raising 404/400 if missing."""
    matches = search_locations(query, limit=1)
    if not matches:
        raise GeocodingError(f"Could not find location: '{query}'.", status_code=404)
    return matches[0]
