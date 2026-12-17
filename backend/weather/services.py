"""Weather forecast retrieval (Open-Meteo primary, MET Norway Locationforecast fallback), unit normalization, and ETA matching."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 35
HOURLY_VARIABLES = "wind_speed_10m,rain,showers,snowfall,precipitation,temperature_2m,weather_code"
_SERIES_CACHE: dict[tuple[str, float, float, int], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 300.0


class WeatherServiceError(Exception):
    """Raised when all weather providers fail or return malformed responses."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _convert_wind_to_mph(value: float | None, unit: str | None) -> float | None:
    if value is None:
        return None
    u = (unit or "mph").strip().lower()
    if u in ("mph", "mp/h"):
        return round(float(value), 2)
    if u in ("km/h", "kmh"):
        return round(float(value) * 0.621371, 2)
    if u in ("m/s", "ms"):
        return round(float(value) * 2.236936, 2)
    if u in ("kn", "knots", "kt"):
        return round(float(value) * 1.150779, 2)
    return round(float(value), 2)


def _convert_precip_to_inches(value: float | None, unit: str | None) -> float | None:
    if value is None:
        return None
    u = (unit or "inch").strip().lower()
    if u in ("inch", "in", "inches"):
        return round(float(value), 4)
    if u == "mm":
        return round(float(value) / 25.4, 4)
    if u == "cm":
        return round(float(value) / 2.54, 4)
    return round(float(value), 4)


def _convert_temp_to_fahrenheit(value: float | None, unit: str | None) -> float | None:
    if value is None:
        return None
    u = (unit or "").strip().lower()
    if "c" in u:
        return round((float(value) * 9.0 / 5.0) + 32.0, 1)
    return round(float(value), 1)


def _combine_liquid_rainfall_inches(
    rain_in: float | None,
    showers_in: float | None,
) -> float | None:
    """Combine liquid rain and convective showers in inches/hr, preserving None when both are missing."""
    if rain_in is not None and showers_in is not None:
        return round(rain_in + showers_in, 4)
    if rain_in is not None:
        return rain_in
    if showers_in is not None:
        return showers_in
    return None


def _parse_open_meteo_hourly(item: dict[str, Any]) -> dict[str, Any]:
    """Normalize a single-location Open-Meteo response into an indexed hourly dict."""
    hourly = item.get("hourly") or {}
    units = item.get("hourly_units") or {}
    times_raw = hourly.get("time") or []

    parsed_times: list[datetime] = []
    for ts in times_raw:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        parsed_times.append(dt)

    winds = hourly.get("wind_speed_10m") or []
    rains = hourly.get("rain") or []
    showers = hourly.get("showers") or []
    snows = hourly.get("snowfall") or []
    precips = hourly.get("precipitation") or []
    temps = hourly.get("temperature_2m") or []
    codes = hourly.get("weather_code") or []

    wind_unit = units.get("wind_speed_10m", "mph")
    rain_unit = units.get("rain", "inch")
    showers_unit = units.get("showers", rain_unit)
    snow_unit = units.get("snowfall", "inch")
    temp_unit = units.get("temperature_2m", "°F")

    slots: list[dict[str, Any]] = []
    for idx, dt in enumerate(parsed_times):
        raw_wind = winds[idx] if idx < len(winds) else None
        raw_rain = rains[idx] if idx < len(rains) else None
        raw_showers = showers[idx] if idx < len(showers) else None
        raw_snow = snows[idx] if idx < len(snows) else None
        raw_precip = precips[idx] if idx < len(precips) else None
        raw_temp = temps[idx] if idx < len(temps) else None
        raw_code = codes[idx] if idx < len(codes) else None

        rain_in = _convert_precip_to_inches(raw_rain, rain_unit)
        showers_in = _convert_precip_to_inches(raw_showers, showers_unit)

        slots.append(
            {
                "dt": dt,
                "timestamp": dt.isoformat(),
                "wind_mph": _convert_wind_to_mph(raw_wind, wind_unit),
                "rain_in_hr": _combine_liquid_rainfall_inches(rain_in, showers_in),
                "snow_in_hr": _convert_precip_to_inches(raw_snow, snow_unit),
                "precipitation_in_hr": _convert_precip_to_inches(raw_precip, rain_unit),
                "temperature_f": _convert_temp_to_fahrenheit(raw_temp, temp_unit),
                "weather_code": raw_code,
            }
        )

    return {
        "provider": "Open-Meteo",
        "latitude": item.get("latitude"),
        "longitude": item.get("longitude"),
        "units": {
            "wind_speed_10m": wind_unit,
            "rain": rain_unit,
            "showers": showers_unit,
            "snowfall": snow_unit,
            "temperature_2m": temp_unit,
        },
        "slots": slots,
    }


def _parse_met_no_timeseries(payload: dict[str, Any], lat: float, lon: float) -> dict[str, Any]:
    """Normalize MET Norway Locationforecast 2.0 GeoJSON into our standard hourly slot format."""
    props = payload.get("properties") or {}
    meta_units = (props.get("meta") or {}).get("units") or {}
    wind_unit = meta_units.get("wind_speed", "m/s")
    precip_unit = meta_units.get("precipitation_amount", "mm")
    temp_unit = meta_units.get("air_temperature", "celsius")
    temp_unit_flag = "°C" if "c" in temp_unit.lower() else "°F"

    slots: list[dict[str, Any]] = []
    for entry in props.get("timeseries") or []:
        time_str = entry.get("time")
        if not time_str:
            continue
        dt = _to_utc(datetime.fromisoformat(time_str.replace("Z", "+00:00")))
        data = entry.get("data") or {}
        instant = (data.get("instant") or {}).get("details") or {}
        next_1h = data.get("next_1_hours") or {}
        next_6h = data.get("next_6_hours") or {}

        wind_raw = instant.get("wind_speed")
        temp_raw = instant.get("air_temperature")

        if next_1h:
            precip_raw = (next_1h.get("details") or {}).get("precipitation_amount")
            symbol = ((next_1h.get("summary") or {}).get("symbol_code") or "").lower()
            hours_span = 1.0
        elif next_6h:
            precip_raw = (next_6h.get("details") or {}).get("precipitation_amount")
            symbol = ((next_6h.get("summary") or {}).get("symbol_code") or "").lower()
            hours_span = 6.0
        else:
            precip_raw = None
            symbol = ""
            hours_span = 1.0

        precip_rate_in_hr = None
        if precip_raw is not None:
            precip_in_total = _convert_precip_to_inches(float(precip_raw), precip_unit)
            precip_rate_in_hr = round((precip_in_total or 0.0) / hours_span, 4)

        rain_in_hr = 0.0
        snow_in_hr = 0.0
        if precip_rate_in_hr is not None:
            if "snow" in symbol:
                # MET Norway reports liquid-water equivalent mm; ~10:1 snow depth ratio
                snow_in_hr = round(precip_rate_in_hr * 10.0, 4)
            elif "sleet" in symbol:
                rain_in_hr = round(precip_rate_in_hr * 0.5, 4)
                snow_in_hr = round(precip_rate_in_hr * 5.0, 4)
            else:
                rain_in_hr = precip_rate_in_hr
        else:
            rain_in_hr = None
            snow_in_hr = None

        slots.append(
            {
                "dt": dt,
                "timestamp": dt.isoformat(),
                "wind_mph": _convert_wind_to_mph(wind_raw, wind_unit),
                "rain_in_hr": rain_in_hr,
                "snow_in_hr": snow_in_hr,
                "precipitation_in_hr": precip_rate_in_hr,
                "temperature_f": _convert_temp_to_fahrenheit(temp_raw, temp_unit_flag),
                "weather_code": symbol or None,
            }
        )

    return {
        "provider": "MET Norway Locationforecast (Open-Meteo fallback)",
        "latitude": lat,
        "longitude": lon,
        "units": {
            "wind_speed_10m": "mph",
            "rain": "inch",
            "snowfall": "inch",
            "temperature_2m": "°F",
        },
        "slots": slots,
    }


def _compute_forecast_days(max_target_dt: datetime) -> int:
    """Compute how many forecast days to request from Open-Meteo (1..16)."""
    now_utc = datetime.now(timezone.utc)
    delta_days = (max_target_dt - now_utc).total_seconds() / 86400.0
    if delta_days <= 2.5:
        return 3
    if delta_days <= 6.5:
        return 7
    if delta_days <= 15.0:
        return min(16, int(delta_days) + 2)
    return 16


def _fetch_single_met_no(lat: float, lon: float) -> dict[str, Any]:
    cache_key = ("metno", round(lat, 2), round(lon, 2), 0)
    now = time.monotonic()
    cached = _SERIES_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    url = f"{settings.MET_NO_BASE_URL}/weatherapi/locationforecast/2.0/compact"
    headers = {
        "User-Agent": settings.MET_NO_USER_AGENT,
        "Accept": "application/json",
    }
    resp = requests.get(
        url,
        params={"lat": round(lat, 4), "lon": round(lon, 4)},
        headers=headers,
        timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
    )
    if resp.status_code == 429:
        raise WeatherServiceError("Weather fallback rate limit reached.", status_code=429)
    resp.raise_for_status()
    parsed = _parse_met_no_timeseries(resp.json(), lat, lon)
    _SERIES_CACHE[cache_key] = (time.monotonic(), parsed)
    return parsed


def _fetch_met_no_batch(coordinates: list[tuple[float, float]]) -> list[dict[str, Any]]:
    unique_coords: list[tuple[float, float]] = []
    coord_map: dict[tuple[float, float], int] = {}
    coord_keys: list[tuple[float, float]] = []

    for lat, lon in coordinates:
        key = (round(lat, 2), round(lon, 2))
        coord_keys.append(key)
        if key not in coord_map:
            coord_map[key] = len(unique_coords)
            unique_coords.append((lat, lon))

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            unique_results = list(
                pool.map(lambda pt: _fetch_single_met_no(pt[0], pt[1]), unique_coords)
            )
    except WeatherServiceError:
        raise
    except requests.Timeout as exc:
        raise WeatherServiceError("Weather forecast fallback request timed out.", status_code=504) from exc
    except requests.RequestException as exc:
        raise WeatherServiceError(f"Weather forecast fallback unavailable: {exc}", status_code=502) from exc

    return [unique_results[coord_map[k]] for k in coord_keys]


def fetch_hourly_forecasts_batch(
    coordinates: list[tuple[float, float]],
    max_target_dt: datetime | None = None,
) -> list[dict[str, Any]]:
    """Fetch hourly weather forecasts for (lat, lon) coordinates.

    Tries Open-Meteo first; if Open-Meteo returns 429 rate-limit or 5xx/network failure,
    transparently falls back to MET Norway Locationforecast 2.0.
    """
    if not coordinates:
        return []

    forecast_days = _compute_forecast_days(
        _to_utc(max_target_dt) if max_target_dt else (datetime.now(timezone.utc) + timedelta(hours=48))
    )

    # Deduplicate coordinates on ~1km grid before querying Open-Meteo
    unique_coords: list[tuple[float, float]] = []
    coord_map: dict[tuple[float, float], int] = {}
    coord_keys: list[tuple[float, float]] = []
    for lat, lon in coordinates:
        key = (round(lat, 2), round(lon, 2))
        coord_keys.append(key)
        if key not in coord_map:
            coord_map[key] = len(unique_coords)
            unique_coords.append((lat, lon))

    url = f"{settings.OPEN_METEO_BASE_URL}/v1/forecast"
    unique_parsed: list[dict[str, Any]] = []
    open_meteo_failed_reason: str | None = None

    for start in range(0, len(unique_coords), BATCH_SIZE):
        chunk = unique_coords[start : start + BATCH_SIZE]
        lats = ",".join(f"{lat:.5f}" for lat, _ in chunk)
        lons = ",".join(f"{lon:.5f}" for _, lon in chunk)
        params = {
            "latitude": lats,
            "longitude": lons,
            "hourly": HOURLY_VARIABLES,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "UTC",
            "forecast_days": forecast_days,
        }

        try:
            resp = requests.get(
                url,
                params=params,
                timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
            )
        except (requests.Timeout, requests.RequestException) as exc:
            open_meteo_failed_reason = f"Open-Meteo network error: {exc}"
            break

        if resp.status_code == 429 or resp.status_code >= 500:
            open_meteo_failed_reason = f"Open-Meteo HTTP {resp.status_code}"
            logger.warning("%s; falling back to MET Norway Locationforecast", open_meteo_failed_reason)
            break

        if resp.status_code >= 400:
            raise WeatherServiceError(
                f"Weather forecast service returned HTTP {resp.status_code}.",
                status_code=502,
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            open_meteo_failed_reason = f"Invalid Open-Meteo JSON: {exc}"
            break

        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            unique_parsed.append(_parse_open_meteo_hourly(item))

    if open_meteo_failed_reason is not None or len(unique_parsed) != len(unique_coords):
        return _fetch_met_no_batch(coordinates)

    return [unique_parsed[coord_map[k]] for k in coord_keys]


def match_forecast_for_timestamp(
    forecast_series: dict[str, Any],
    target_iso: str | datetime,
) -> dict[str, Any]:
    """Match the closest hourly forecast slot within <= 60 minutes (or <= 3h for 6h tail slots) of target_iso.

    Never substitutes current weather if target_iso falls outside available forecast hours
    or if the hourly values are null.
    """
    target_dt = (
        _to_utc(target_iso)
        if isinstance(target_iso, datetime)
        else _to_utc(datetime.fromisoformat(target_iso.replace("Z", "+00:00")))
    )
    provider = forecast_series.get("provider", "Open-Meteo")
    slots = forecast_series.get("slots") or []
    if not slots:
        return {
            "forecast_available": False,
            "forecast_timestamp": None,
            "forecast_status": "Weather forecast unavailable for requested arrival time.",
            "provider": provider,
            "wind_mph": None,
            "rain_in_hr": None,
            "snow_in_hr": None,
            "temperature_f": None,
            "weather_code": None,
        }

    first_dt = slots[0]["dt"]
    last_dt = slots[-1]["dt"]
    if target_dt < (first_dt - timedelta(minutes=30)) or target_dt > (last_dt + timedelta(minutes=30)):
        return {
            "forecast_available": False,
            "forecast_timestamp": None,
            "forecast_status": (
                f"Forecast unavailable for {target_dt.isoformat()} "
                f"(available window: {first_dt.isoformat()} to {last_dt.isoformat()})."
            ),
            "provider": provider,
            "wind_mph": None,
            "rain_in_hr": None,
            "snow_in_hr": None,
            "temperature_f": None,
            "weather_code": None,
        }

    best_slot = min(slots, key=lambda s: abs((s["dt"] - target_dt).total_seconds()))
    diff_seconds = abs((best_slot["dt"] - target_dt).total_seconds())

    # Allow up to 3 hours for long-range 6-hour MET Norway tail slots, 60m for hourly slots
    max_gap_seconds = 10800 if "MET Norway" in provider and diff_seconds <= 10800 else 3600

    if (
        diff_seconds > max_gap_seconds
        or best_slot["wind_mph"] is None
        or best_slot["rain_in_hr"] is None
        or best_slot["snow_in_hr"] is None
    ):
        return {
            "forecast_available": False,
            "forecast_timestamp": None,
            "forecast_status": f"Forecast data missing for {target_dt.isoformat()}.",
            "provider": provider,
            "wind_mph": None,
            "rain_in_hr": None,
            "snow_in_hr": None,
            "temperature_f": best_slot.get("temperature_f"),
            "weather_code": best_slot.get("weather_code"),
        }

    return {
        "forecast_available": True,
        "forecast_timestamp": best_slot["timestamp"],
        "forecast_status": "Available",
        "provider": provider,
        "wind_mph": best_slot["wind_mph"],
        "rain_in_hr": best_slot["rain_in_hr"],
        "snow_in_hr": best_slot["snow_in_hr"],
        "temperature_f": best_slot.get("temperature_f"),
        "weather_code": best_slot.get("weather_code"),
    }
