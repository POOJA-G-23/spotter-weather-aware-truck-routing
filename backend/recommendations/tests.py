"""Tests for route risk aggregation, lexicographic priority recommendation, and API validation."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from recommendations.engine import aggregate_route_risk, analyze_routes_complete, recommend_best_route
from risk_engine.classifier import evaluate_checkpoint_risk
from routing.geocoding import GeocodingError
from routing.services import RoutingServiceError
from weather.services import WeatherServiceError


def _make_cp(dist, seg_miles, wind, rain=0.0, snow=0.0, load=20000, available=True):
    risk_eval = evaluate_checkpoint_risk(
        wind_mph=wind,
        rain_in_hr=rain,
        snow_in_hr=snow,
        load_weight_lb=load,
        forecast_available=available,
    )
    return {
        "index": 0,
        "label": f"Mile {dist}",
        "lat": 41.0,
        "lon": -87.0,
        "distance_from_origin_miles": dist,
        "segment_miles": seg_miles,
        "elapsed_minutes": dist,
        "estimated_arrival_time": "2026-12-16T10:00:00+00:00",
        "weather": {
            "forecast_available": available,
            "wind_mph": wind,
            "rain_in_hr": rain,
            "snow_in_hr": snow,
        },
        "risk": risk_eval.to_dict(),
    }


class RecommendationPriorityTests(SimpleTestCase):
    def test_lexicographic_priority_severe_beats_high_and_average(self):
        # Route 1: lower average risk (mostly Low) but 25 Severe miles
        r1_cps = [
            _make_cp(0, 25, wind=48.0),   # Severe (25 mi)
            _make_cp(25, 25, wind=10.0),  # Low
            _make_cp(50, 25, wind=10.0),  # Low
            _make_cp(75, 25, wind=10.0),  # Low
        ]
        # Route 2: higher average risk (all High -> avg 3.0 vs r1 avg 1.75) but 0 Severe miles
        r2_cps = [
            _make_cp(0, 25, wind=36.0),   # High
            _make_cp(25, 25, wind=36.0),  # High
            _make_cp(50, 25, wind=36.0),  # High
            _make_cp(75, 25, wind=36.0),  # High
        ]
        r1 = {"id": "route-1", "name": "Route 1", "summary": "I-90", "distance_miles": 100.0, "duration_minutes": 90.0}
        r2 = {"id": "route-2", "name": "Route 2", "summary": "I-80", "distance_miles": 100.0, "duration_minutes": 110.0}
        r1["metrics"] = aggregate_route_risk(r1, r1_cps)
        r2["metrics"] = aggregate_route_risk(r2, r2_cps)

        rec = recommend_best_route([r1, r2])
        self.assertEqual(rec["recommended_route_id"], "route-2")
        self.assertFalse(r2["metrics"]["is_safe"])  # High risk is NOT labeled safe

    def test_lexicographic_tiebreak_high_then_avg_then_duration(self):
        # Both 0 Severe, Route A has 0 High (Moderate avg 2.0), Route B has 25 High (avg 1.5)
        ra = {"id": "route-a", "name": "Route A", "summary": "A", "distance_miles": 100.0, "duration_minutes": 130.0}
        rb = {"id": "route-b", "name": "Route B", "summary": "B", "distance_miles": 100.0, "duration_minutes": 90.0}
        ra["metrics"] = aggregate_route_risk(ra, [_make_cp(0, 50, 28.0), _make_cp(50, 50, 28.0)])
        rb["metrics"] = aggregate_route_risk(rb, [_make_cp(0, 25, 36.0), _make_cp(25, 75, 10.0)])

        rec = recommend_best_route([rb, ra])
        self.assertEqual(rec["recommended_route_id"], "route-a")

    def test_no_travel_route_excluded_when_safe_alternative_exists(self):
        # Route 1 has 1 No Travel checkpoint (load > 30,000 lb + 46 mph wind) even though fast
        r1_cps = [_make_cp(0, 25, wind=46.0, load=35000), _make_cp(25, 25, wind=10.0, load=35000)]
        r2_cps = [_make_cp(0, 25, wind=36.0, load=35000), _make_cp(25, 25, wind=36.0, load=35000)]
        r1 = {"id": "route-1", "name": "Route 1", "summary": "Fast", "distance_miles": 50.0, "duration_minutes": 50.0}
        r2 = {"id": "route-2", "name": "Route 2", "summary": "Alt", "distance_miles": 60.0, "duration_minutes": 70.0}
        r1["metrics"] = aggregate_route_risk(r1, r1_cps)
        r2["metrics"] = aggregate_route_risk(r2, r2_cps)

        rec = recommend_best_route([r1, r2])
        self.assertEqual(rec["recommended_route_id"], "route-2")
        self.assertFalse(rec["all_routes_unsafe"])

    def test_all_routes_no_travel_flagged_unsafe(self):
        r1 = {"id": "route-1", "name": "Route 1", "summary": "R1", "distance_miles": 50.0, "duration_minutes": 50.0}
        r2 = {"id": "route-2", "name": "Route 2", "summary": "R2", "distance_miles": 60.0, "duration_minutes": 60.0}
        r1["metrics"] = aggregate_route_risk(r1, [_make_cp(0, 50, wind=60.0)])
        r2["metrics"] = aggregate_route_risk(r2, [_make_cp(0, 60, wind=58.0)])

        rec = recommend_best_route([r1, r2])
        self.assertTrue(rec["all_routes_unsafe"])
        self.assertFalse(rec["recommended_route_safe"])
        self.assertIn("no safe route", rec["headline"].lower())


class CompleteAnalysisApiTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_negative_load_weight_rejected(self):
        resp = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Chicago, IL"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "2026-12-16T08:00:00Z",
                "load_weight_lb": -500,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    @patch("recommendations.views.fetch_hourly_forecasts_batch", create=True)
    @patch("recommendations.engine.fetch_hourly_forecasts_batch")
    @patch("recommendations.views.generate_alternative_routes")
    @patch("recommendations.views.resolve_location_input")
    def test_complete_analysis_end_to_end(
        self,
        mock_resolve,
        mock_routes,
        mock_weather,
        _mock_unused,
    ):
        mock_resolve.side_effect = [
            {"lat": 41.8781, "lon": -87.6298, "short_name": "Chicago, IL", "display_name": "Chicago, IL"},
            {"lat": 43.0389, "lon": -87.9065, "short_name": "Milwaukee, WI", "display_name": "Milwaukee, WI"},
        ]
        mock_routes.return_value = {
            "routes": [
                {
                    "id": "route-1",
                    "name": "Route 1",
                    "summary": "via I-94 N",
                    "provider": "OpenRouteService (driving-hgv)",
                    "distance_miles": 92.0,
                    "duration_minutes": 90.0,
                    "estimated_arrival_time": "2026-12-16T09:30:00+00:00",
                    "geometry": [[41.8781, -87.6298], [42.45, -87.85], [43.0389, -87.9065]],
                },
                {
                    "id": "route-2",
                    "name": "Route 2",
                    "summary": "via US-41 N",
                    "provider": "OpenRouteService (driving-hgv)",
                    "distance_miles": 98.0,
                    "duration_minutes": 105.0,
                    "estimated_arrival_time": "2026-12-16T09:45:00+00:00",
                    "geometry": [[41.8781, -87.6298], [42.50, -88.00], [43.0389, -87.9065]],
                },
            ],
            "requested_count": 3,
            "returned_count": 2,
            "warnings": [],
        }

        # Build 49 hourly slots starting at 08:00 UTC for each checkpoint
        slots = [
            {
                "dt": datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc),
                "timestamp": "2026-12-16T08:00:00+00:00",
                "wind_mph": 15.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": 34.0,
                "weather_code": 2,
            }
        ]
        # Dynamic side effect returning one series per coordinate requested
        mock_weather.side_effect = lambda coords, max_target_dt=None: [
            {"slots": slots} for _ in coords
        ]

        resp = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Chicago, IL"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "2026-12-16T08:00:00Z",
                "load_weight_lb": 38000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 2)
        self.assertEqual(body["recommendation"]["recommended_route_id"], "route-1")
        self.assertEqual(len(body["heatmap"]["hours"]), 49)

    @patch("recommendations.engine.fetch_hourly_forecasts_batch")
    def test_missing_forecasts_never_treated_as_low_risk_and_heatmap_tracks_hourly_changes(
        self, mock_weather
    ):
        dep = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        routes = [
            {
                "id": "route-1",
                "name": "Route 1",
                "summary": "via I-94",
                "provider": "OSRM",
                "distance_miles": 50.0,
                "duration_minutes": 60.0,
                "estimated_arrival_time": "2026-12-16T09:00:00+00:00",
                "geometry": [[41.8781, -87.6298], [42.60, -87.85]],
            }
        ]

        # Only cover hour 0 and hour 2 (hour 1 and hours 3..48 unavailable)
        slots = [
            {
                "dt": dep,
                "timestamp": dep.isoformat(),
                "wind_mph": 10.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": 35.0,
                "weather_code": 1,
            },
            {
                "dt": dep + timedelta(hours=2),
                "timestamp": (dep + timedelta(hours=2)).isoformat(),
                "wind_mph": 48.0,  # Severe wind, escalates to No Travel with 35k lb load
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": 32.0,
                "weather_code": 3,
            },
        ]
        mock_weather.side_effect = lambda coords, max_target_dt=None: [{"slots": slots} for _ in coords]

        res = analyze_routes_complete(
            routes=routes,
            departure_dt=dep,
            load_weight_lb=35000,
            interval_miles=25,
            origin_label="Chicago",
            destination_label="North",
        )
        # Hour 0 is Low, Hour 2 escalates to No Travel, Hour 10 is out of range -> Unknown
        h0 = res["heatmap"]["hours"][0]
        h2 = res["heatmap"]["hours"][2]
        h10 = res["heatmap"]["hours"][10]
        self.assertTrue(h0["forecast_available"])
        self.assertEqual(h0["routes"][0]["points"][0]["load_adjusted_risk"], "Low")
        self.assertTrue(h2["forecast_available"])
        self.assertEqual(h2["routes"][0]["points"][0]["load_adjusted_risk"], "No Travel")
        self.assertFalse(h10["forecast_available"])
        self.assertEqual(h10["routes"][0]["points"][0]["load_adjusted_risk"], "Unknown")
        self.assertNotEqual(h10["routes"][0]["points"][0]["load_adjusted_risk"], "Low")

    def test_invalid_interval_and_datetime_rejected(self):
        resp = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Chicago, IL"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "not-a-date",
                "load_weight_lb": 20000,
                "checkpoint_interval_miles": 15,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    @patch("recommendations.views.resolve_location_input")
    def test_api_propagates_geocoding_not_found(self, mock_resolve):
        mock_resolve.side_effect = GeocodingError("Could not find location: 'Nowhere'.", status_code=404)
        resp = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Nowhere"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "2026-12-16T08:00:00Z",
                "load_weight_lb": 20000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 404)
        self.assertIn("Could not find location", resp.json()["error"])

    @patch("recommendations.views.generate_alternative_routes")
    @patch("recommendations.views.resolve_location_input")
    def test_api_propagates_routing_and_weather_errors(self, mock_resolve, mock_routes):
        mock_resolve.side_effect = [
            {"lat": 41.8781, "lon": -87.6298, "short_name": "Chicago, IL", "display_name": "Chicago, IL"},
            {"lat": 43.0389, "lon": -87.9065, "short_name": "Milwaukee, WI", "display_name": "Milwaukee, WI"},
        ]
        mock_routes.side_effect = RoutingServiceError("Routing provider unavailable", status_code=502)
        resp = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Chicago, IL"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "2026-12-16T08:00:00Z",
                "load_weight_lb": 20000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 502)
        self.assertIn("Routing provider unavailable", resp.json()["error"])

        mock_resolve.side_effect = [
            {"lat": 41.8781, "lon": -87.6298, "short_name": "Chicago, IL", "display_name": "Chicago, IL"},
            {"lat": 43.0389, "lon": -87.9065, "short_name": "Milwaukee, WI", "display_name": "Milwaukee, WI"},
        ]
        mock_routes.side_effect = WeatherServiceError("Weather provider down", status_code=502)
        resp2 = self.client.post(
            "/api/recommendations/analyze/",
            data={
                "origin": {"query": "Chicago, IL"},
                "destination": {"query": "Milwaukee, WI"},
                "departure_datetime": "2026-12-16T08:00:00Z",
                "load_weight_lb": 20000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp2.status_code, 502)
        self.assertIn("Weather provider down", resp2.json()["error"])

    @patch("recommendations.engine.fetch_hourly_forecasts_batch")
    def test_all_six_risk_categories_with_simulated_weather(self, mock_weather):
        """Simulate a 50-mile corridor at 10-mile intervals covering Low, Moderate, High, Severe, No Travel, and Unknown."""
        dep = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        route = {
            "id": "route-1",
            "name": "Route 1",
            "summary": "Simulated Storm Corridor",
            "provider": "OpenRouteService (driving-hgv)",
            "distance_miles": 50.0,
            "duration_minutes": 300.0,  # 1 hour per 10 miles -> ETAs at +0h, +1h, +2h, +3h, +4h, +5h
            "estimated_arrival_time": (dep + timedelta(hours=5)).isoformat(),
            "geometry": [[41.0, -87.6], [41.72, -87.6]],
        }

        # 6 checkpoints: 0 mi (+0h), 10 mi (+1h), 20 mi (+2h), 30 mi (+3h), 40 mi (+4h), 50 mi (+5h)
        # Load = 42,000 lb so:
        #   CP0 (+0h): wind 12, rain 0.00, snow 0.00 -> Low
        #   CP1 (+1h): wind 28, rain 0.00, snow 0.00 -> Moderate
        #   CP2 (+2h): wind 15, rain 0.30, snow 0.00 -> High (rainfall)
        #   CP3 (+3h): wind 38, rain 0.00, snow 0.00 + 42k lb -> base High, load-adjusted Severe
        #   CP4 (+4h): wind 47, rain 0.00, snow 0.00 + 42k lb -> base Severe, load-adjusted No Travel
        #   CP5 (+5h): missing slot (None) -> Unknown
        scenarios = [
            (0, 12.0, 0.0, 0.0),
            (1, 28.0, 0.0, 0.0),
            (2, 15.0, 0.30, 0.0),
            (3, 38.0, 0.0, 0.0),
            (4, 47.0, 0.0, 0.0),
            (5, None, 0.0, 0.0),
        ]
        slots = [
            {
                "dt": dep + timedelta(hours=h),
                "timestamp": (dep + timedelta(hours=h)).isoformat(),
                "wind_mph": w,
                "rain_in_hr": r,
                "snow_in_hr": s,
                "temperature_f": 33.0,
                "weather_code": 3,
            }
            for h, w, r, s in scenarios
        ]
        mock_weather.side_effect = lambda coords, max_target_dt=None: [{"slots": slots} for _ in coords]

        res = analyze_routes_complete(
            routes=[route],
            departure_dt=dep,
            load_weight_lb=42000,
            interval_miles=10,
            origin_label="Origin",
            destination_label="Destination",
        )
        cps = res["routes"][0]["checkpoints"]
        self.assertEqual(len(cps), 6)

        expected = [
            ("Low", "Low", False, "Low thresholds"),
            ("Moderate", "Moderate", False, "25-34 mph Moderate"),
            ("High", "High", False, "0.25-0.50 in/hr High"),
            ("High", "Severe", True, "40,000 lb"),
            ("Severe", "No Travel", True, "30,000 lb"),
            ("Unknown", "Unknown", False, "unavailable"),
        ]
        for idx, (exp_wx, exp_final, exp_load_applied, exp_reason_substr) in enumerate(expected):
            risk = cps[idx]["risk"]
            self.assertEqual(risk["weather_risk"], exp_wx, f"CP{idx} base weather_risk mismatch")
            self.assertEqual(risk["load_adjusted_risk"], exp_final, f"CP{idx} final risk mismatch")
            self.assertEqual(risk["load_rule_applied"], exp_load_applied, f"CP{idx} load_rule_applied mismatch")
            self.assertIn(exp_reason_substr, risk["reason"], f"CP{idx} reason missing '{exp_reason_substr}'")

        m = res["routes"][0]["metrics"]
        self.assertEqual(m["low_checkpoints"], 1)
        self.assertEqual(m["moderate_checkpoints"], 1)
        self.assertEqual(m["high_checkpoints"], 1)
        self.assertEqual(m["severe_checkpoints"], 1)
        self.assertEqual(m["no_travel_checkpoints"], 1)
        self.assertEqual(m["unknown_checkpoints"], 1)
        self.assertTrue(res["recommendation"]["all_routes_unsafe"])

    @patch("recommendations.engine.fetch_hourly_forecasts_batch")
    def test_heatmap_timeline_preserves_hourly_temperature_and_none(self, mock_weather):
        dep = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        route = {
            "id": "route-1",
            "name": "Route 1",
            "summary": "Temp Timeline Corridor",
            "provider": "OpenRouteService (driving-hgv)",
            "distance_miles": 10.0,
            "duration_minutes": 60.0,
            "estimated_arrival_time": (dep + timedelta(hours=1)).isoformat(),
            "geometry": [[41.0, -87.6], [41.15, -87.6]],
        }
        slots = [
            {
                "dt": dep,
                "timestamp": dep.isoformat(),
                "wind_mph": 10.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": 0.0,
                "weather_code": 1,
            },
            {
                "dt": dep + timedelta(hours=1),
                "timestamp": (dep + timedelta(hours=1)).isoformat(),
                "wind_mph": 12.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": 68.5,
                "weather_code": 2,
            },
            {
                "dt": dep + timedelta(hours=2),
                "timestamp": (dep + timedelta(hours=2)).isoformat(),
                "wind_mph": 14.0,
                "rain_in_hr": 0.0,
                "snow_in_hr": 0.0,
                "temperature_f": None,
                "weather_code": 3,
            },
        ]
        mock_weather.side_effect = lambda coords, max_target_dt=None: [{"slots": slots} for _ in coords]

        res = analyze_routes_complete(
            routes=[route],
            departure_dt=dep,
            load_weight_lb=20000,
            interval_miles=10,
            origin_label="Origin",
            destination_label="Destination",
        )
        hours = res["heatmap"]["hours"]
        self.assertEqual(hours[0]["routes"][0]["points"][0]["temperature_f"], 0.0)
        self.assertEqual(hours[1]["routes"][0]["points"][0]["temperature_f"], 68.5)
        self.assertIsNone(hours[2]["routes"][0]["points"][0]["temperature_f"])
        # Beyond max forecast horizon (+10h) -> unavailable forecast with None temperature
        self.assertFalse(hours[10]["routes"][0]["points"][0]["forecast_available"])
        self.assertIsNone(hours[10]["routes"][0]["points"][0]["temperature_f"])
