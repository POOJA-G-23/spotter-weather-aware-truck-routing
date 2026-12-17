"""Tests for Open-Meteo unit normalization and missing forecast handling."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from weather.services import (
    _SERIES_CACHE,
    _parse_met_no_timeseries,
    _parse_open_meteo_hourly,
    fetch_hourly_forecasts_batch,
    match_forecast_for_timestamp,
)


class WeatherForecastParsingTests(SimpleTestCase):
    def test_unit_conversion_from_metric_to_imperial(self):
        sample = {
            "latitude": 41.88,
            "longitude": -87.63,
            "hourly_units": {
                "wind_speed_10m": "km/h",
                "rain": "mm",
                "snowfall": "cm",
                "temperature_2m": "°C",
            },
            "hourly": {
                "time": ["2026-12-16T10:00", "2026-12-16T11:00"],
                "wind_speed_10m": [40.2336, 80.4672],  # ~25 mph, ~50 mph
                "rain": [25.4, 0.0],                   # 1.0 in/hr, 0.0
                "snowfall": [2.54, 5.08],              # 1.0 in/hr, 2.0 in/hr
                "precipitation": [25.4, 5.08],
                "temperature_2m": [0.0, -5.0],
                "weather_code": [63, 73],
            },
        }
        parsed = _parse_open_meteo_hourly(sample)
        slot0 = parsed["slots"][0]
        self.assertAlmostEqual(slot0["wind_mph"], 25.0, places=1)
        self.assertAlmostEqual(slot0["rain_in_hr"], 1.0, places=2)
        self.assertAlmostEqual(slot0["snow_in_hr"], 1.0, places=2)
        self.assertAlmostEqual(slot0["temperature_f"], 32.0, places=1)

    def test_missing_forecast_when_eta_out_of_range_never_substitutes_current(self):
        parsed = _parse_open_meteo_hourly(
            {
                "hourly_units": {"wind_speed_10m": "mph", "rain": "inch", "snowfall": "inch"},
                "hourly": {
                    "time": ["2026-12-16T10:00", "2026-12-16T11:00"],
                    "wind_speed_10m": [10.0, 12.0],
                    "rain": [0.0, 0.0],
                    "snowfall": [0.0, 0.0],
                },
            }
        )
        far_future = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)
        matched = match_forecast_for_timestamp(parsed, far_future)
        self.assertFalse(matched["forecast_available"])
        self.assertIsNone(matched["wind_mph"])
        self.assertIsNone(matched["forecast_timestamp"])
        self.assertIn("unavailable", matched["forecast_status"].lower())

    def test_missing_forecast_when_hourly_values_are_null(self):
        parsed = _parse_open_meteo_hourly(
            {
                "hourly_units": {"wind_speed_10m": "mph", "rain": "inch", "snowfall": "inch"},
                "hourly": {
                    "time": ["2026-12-16T10:00"],
                    "wind_speed_10m": [None],
                    "rain": [0.0],
                    "snowfall": [0.0],
                },
            }
        )
        matched = match_forecast_for_timestamp(parsed, "2026-12-16T10:15:00+00:00")
        self.assertFalse(matched["forecast_available"])

    def test_met_no_fallback_parsing_converts_units_and_snow(self):
        payload = {
            "properties": {
                "meta": {
                    "units": {
                        "wind_speed": "m/s",
                        "precipitation_amount": "mm",
                        "air_temperature": "celsius",
                    }
                },
                "timeseries": [
                    {
                        "time": "2026-12-16T10:00:00Z",
                        "data": {
                            "instant": {"details": {"wind_speed": 10.0, "air_temperature": -2.0}},
                            "next_1_hours": {
                                "summary": {"symbol_code": "heavysnow"},
                                "details": {"precipitation_amount": 2.54},
                            },
                        },
                    }
                ],
            }
        }
        parsed = _parse_met_no_timeseries(payload, 41.88, -87.63)
        slot = parsed["slots"][0]
        self.assertAlmostEqual(slot["wind_mph"], 22.37, places=1)
        self.assertAlmostEqual(slot["rain_in_hr"], 0.0, places=3)
        self.assertAlmostEqual(slot["snow_in_hr"], 1.0, places=2)
        self.assertAlmostEqual(slot["temperature_f"], 28.4, places=1)

    def test_rain_and_showers_combination_and_none_handling(self):
        sample = {
            "hourly_units": {
                "wind_speed_10m": "mph",
                "rain": "inch",
                "showers": "inch",
                "snowfall": "inch",
            },
            "hourly": {
                "time": [
                    "2026-12-17T00:00",
                    "2026-12-17T01:00",
                    "2026-12-17T02:00",
                    "2026-12-17T03:00",
                    "2026-12-17T04:00",
                    "2026-12-17T05:00",
                ],
                "wind_speed_10m": [5.0, 5.0, 5.0, 5.0, 5.0, 5.0],
                "rain": [0.0, 0.004, 0.004, None, 0.004, None],
                "showers": [0.004, 0.0, 0.004, None, None, 0.004],
                "snowfall": [1.5, 0.0, 0.0, 0.0, 0.0, 0.0],  # Must NOT be included in rain_in_hr
            },
        }
        parsed = _parse_open_meteo_hourly(sample)
        slots = parsed["slots"]
        # 1. Rain=0.0, Showers=0.004 -> 0.004 (and snowfall 1.5 stays separate)
        self.assertAlmostEqual(slots[0]["rain_in_hr"], 0.004, places=4)
        self.assertAlmostEqual(slots[0]["snow_in_hr"], 1.5, places=4)
        # 2. Rain=0.004, Showers=0.0 -> 0.004
        self.assertAlmostEqual(slots[1]["rain_in_hr"], 0.004, places=4)
        # 3. Rain=0.004, Showers=0.004 -> 0.008
        self.assertAlmostEqual(slots[2]["rain_in_hr"], 0.008, places=4)
        # 4. Both unavailable -> None
        self.assertIsNone(slots[3]["rain_in_hr"])
        # Only one available -> uses available value
        self.assertAlmostEqual(slots[4]["rain_in_hr"], 0.004, places=4)
        self.assertAlmostEqual(slots[5]["rain_in_hr"], 0.004, places=4)

    def test_met_no_missing_fields_preserve_none_not_zero(self):
        payload = {
            "properties": {
                "meta": {
                    "units": {
                        "wind_speed": "m/s",
                        "precipitation_amount": "mm",
                        "air_temperature": "celsius",
                    }
                },
                "timeseries": [
                    {
                        "time": "2026-12-17T10:00:00Z",
                        "data": {
                            "instant": {"details": {"wind_speed": None, "air_temperature": None}},
                            # Neither next_1_hours nor next_6_hours provided
                        },
                    },
                    {
                        "time": "2026-12-17T11:00:00Z",
                        "data": {
                            "instant": {"details": {"wind_speed": 4.0, "air_temperature": 25.0}},
                            "next_1_hours": {
                                "summary": {"symbol_code": "clearsky_day"},
                                "details": {"precipitation_amount": None},
                            },
                        },
                    },
                ],
            }
        }
        parsed = _parse_met_no_timeseries(payload, 13.08, 80.28)
        slot0, slot1 = parsed["slots"]
        self.assertIsNone(slot0["wind_mph"])
        self.assertIsNone(slot0["rain_in_hr"])
        self.assertIsNone(slot0["snow_in_hr"])
        self.assertIsNone(slot0["temperature_f"])
        self.assertIsNone(slot0["weather_code"])

        self.assertIsNotNone(slot1["wind_mph"])
        self.assertIsNone(slot1["rain_in_hr"])
        self.assertIsNone(slot1["snow_in_hr"])
        self.assertEqual(slot1["weather_code"], "clearsky_day")

        matched = match_forecast_for_timestamp(parsed, "2026-12-17T11:00:00+00:00")
        self.assertFalse(matched["forecast_available"])
        self.assertIsNone(matched["rain_in_hr"])

    @patch("weather.services.requests.get")
    def test_open_meteo_429_triggers_met_no_fallback_and_parses_all_fields(self, mock_get):
        _SERIES_CACHE.clear()
        om_429 = MagicMock()
        om_429.status_code = 429

        met_200 = MagicMock()
        met_200.status_code = 200
        met_200.json.return_value = {
            "properties": {
                "meta": {
                    "units": {
                        "wind_speed": "m/s",
                        "precipitation_amount": "mm",
                        "air_temperature": "celsius",
                    }
                },
                "timeseries": [
                    {
                        "time": "2026-12-17T10:00:00Z",
                        "data": {
                            "instant": {"details": {"wind_speed": 5.0, "air_temperature": 26.0}},
                            "next_1_hours": {
                                "summary": {"symbol_code": "lightrain"},
                                "details": {"precipitation_amount": 2.54},
                            },
                        },
                    }
                ],
            }
        }
        mock_get.side_effect = [om_429, met_200]

        results = fetch_hourly_forecasts_batch(
            [(13.0802, 80.2809)],
            max_target_dt=datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(len(results), 1)
        self.assertIn("MET Norway", results[0]["provider"])
        slot = results[0]["slots"][0]
        self.assertAlmostEqual(slot["wind_mph"], 11.18, places=2)
        self.assertAlmostEqual(slot["rain_in_hr"], 0.1, places=3)
        self.assertAlmostEqual(slot["snow_in_hr"], 0.0, places=3)
        self.assertAlmostEqual(slot["temperature_f"], 78.8, places=1)
        self.assertEqual(slot["weather_code"], "lightrain")
        # Verify User-Agent header was passed to MET Norway
        met_call_headers = mock_get.call_args_list[1].kwargs["headers"]
        self.assertIn("User-Agent", met_call_headers)
        self.assertNotIn("example.com", met_call_headers["User-Agent"].lower())

    def test_open_meteo_temperature_zero_vs_missing_preserves_none(self):
        sample = {
            "hourly_units": {
                "wind_speed_10m": "mph",
                "rain": "inch",
                "showers": "inch",
                "snowfall": "inch",
                "temperature_2m": "°F",
            },
            "hourly": {
                "time": [
                    "2026-12-17T00:00",
                    "2026-12-17T01:00",
                    "2026-12-17T02:00",
                ],
                "wind_speed_10m": [8.0, 9.0, 10.0],
                "rain": [0.0, 0.0, 0.0],
                "showers": [0.0, 0.0, 0.0],
                "snowfall": [0.0, 0.0, 0.0],
                "temperature_2m": [0.0, 72.4, None],
            },
        }
        parsed = _parse_open_meteo_hourly(sample)
        slots = parsed["slots"]
        self.assertEqual(slots[0]["temperature_f"], 0.0)
        self.assertAlmostEqual(slots[1]["temperature_f"], 72.4, places=1)
        self.assertIsNone(slots[2]["temperature_f"])

        matched_zero = match_forecast_for_timestamp(parsed, "2026-12-17T00:00:00+00:00")
        self.assertTrue(matched_zero["forecast_available"])
        self.assertEqual(matched_zero["temperature_f"], 0.0)

        matched_missing_temp = match_forecast_for_timestamp(parsed, "2026-12-17T02:00:00+00:00")
        self.assertTrue(matched_missing_temp["forecast_available"])
        self.assertIsNone(matched_missing_temp["temperature_f"])

        matched_out_of_range = match_forecast_for_timestamp(parsed, "2026-12-20T00:00:00+00:00")
        self.assertFalse(matched_out_of_range["forecast_available"])
        self.assertIsNone(matched_out_of_range["temperature_f"])
