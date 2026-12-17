"""Tests for checkpoint distance sampling, ETA calculation, ORS/OSRM routing, and routing views."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from routing.checkpoints import generate_route_checkpoints, haversine_miles
from routing.geocoding import GeocodingError, _CACHE as GEOCODE_CACHE, search_locations
from routing.services import RoutingServiceError, generate_alternative_routes


def _ors_feature(coords_lon_lat, dist_m, dur_s, road_name):
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coords_lon_lat},
        "properties": {
            "summary": {"distance": dist_m, "duration": dur_s},
            "segments": [{"steps": [{"name": road_name}]}],
        },
    }


class CheckpointSamplingTests(SimpleTestCase):
    def setUp(self):
        self.geometry = [
            [41.0000, -87.6000],
            [42.0000, -87.6000],
        ]
        self.actual_miles = haversine_miles(41.0, -87.6, 42.0, -87.6)
        self.departure = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)

    def test_checkpoints_at_25_mile_intervals_and_segment_sum(self):
        cps = generate_route_checkpoints(
            points_lat_lon=self.geometry,
            interval_miles=25,
            total_duration_minutes=100.0,
            departure_dt=self.departure,
            route_distance_miles=100.0,
            origin_label="Origin City",
            destination_label="Dest City",
        )
        self.assertEqual([c["distance_from_origin_miles"] for c in cps], [0.0, 25.0, 50.0, 75.0, 100.0])
        self.assertAlmostEqual(sum(c["segment_miles"] for c in cps), 100.0, places=2)

    def test_checkpoints_eta_interpolation(self):
        cps = generate_route_checkpoints(
            points_lat_lon=self.geometry,
            interval_miles=50,
            total_duration_minutes=120.0,
            departure_dt=self.departure,
            route_distance_miles=100.0,
        )
        self.assertEqual(cps[0]["estimated_arrival_time"], "2026-12-16T08:00:00+00:00")
        self.assertEqual(cps[1]["estimated_arrival_time"], "2026-12-16T09:00:00+00:00")
        self.assertEqual(cps[2]["estimated_arrival_time"], "2026-12-16T10:00:00+00:00")

    def test_invalid_interval_raises(self):
        with self.assertRaises(ValueError):
            generate_route_checkpoints(
                points_lat_lon=self.geometry,
                interval_miles=15,
                total_duration_minutes=60.0,
                departure_dt=self.departure,
            )


class OpenRouteServiceIntegrationTests(SimpleTestCase):
    def setUp(self):
        self.departure = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        # ~35 miles apart (within ORS 100 km alternative_routes limit)
        self.origin = {"lat": 41.8781, "lon": -87.6298}
        self.dest = {"lat": 42.3600, "lon": -87.8500}

    @override_settings(ORS_API_KEY="test-ors-key", ROUTING_ENABLE_OSRM_FALLBACK=False)
    @patch("routing.services.requests.post")
    def test_ors_driving_hgv_three_alternatives_and_deduplication(self, mock_post):
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "type": "FeatureCollection",
            "features": [
                _ors_feature([[-87.6298, 41.8781], [-87.70, 42.10], [-87.85, 42.36]], 56000, 3200, "I-94 N"),
                # Duplicate of route 1 -> must be filtered out
                _ors_feature([[-87.6298, 41.8781], [-87.70, 42.10], [-87.85, 42.36]], 56100, 3250, "I-94 N"),
                # Distinct route 2
                _ors_feature([[-87.6298, 41.8781], [-87.95, 42.12], [-87.85, 42.36]], 61000, 3600, "I-294 N"),
                # Distinct route 3
                _ors_feature([[-87.6298, 41.8781], [-87.55, 42.15], [-87.85, 42.36]], 64000, 3900, "US-41 N"),
            ],
        }
        mock_post.return_value = resp

        result = generate_alternative_routes(self.origin, self.dest, self.departure)
        self.assertEqual(result["returned_count"], 3)
        self.assertEqual(len(result["routes"]), 3)
        for route in result["routes"]:
            self.assertEqual(route["provider"], "OpenRouteService (driving-hgv)")
        called_url = mock_post.call_args[0][0]
        self.assertIn("/v2/directions/driving-hgv/geojson", called_url)

    @override_settings(ORS_API_KEY="bad-key", ROUTING_ENABLE_OSRM_FALLBACK=False)
    @patch("routing.services.requests.post")
    def test_ors_unauthorized_raises_routing_error(self, mock_post):
        resp = MagicMock()
        resp.status_code = 403
        mock_post.return_value = resp

        with self.assertRaises(RoutingServiceError):
            generate_alternative_routes(self.origin, self.dest, self.departure)

    @override_settings(ORS_API_KEY="", ROUTING_ENABLE_OSRM_FALLBACK=True)
    @patch("routing.services.requests.get")
    def test_osrm_fallback_reports_warning_and_returns_distinct_routes(self, mock_get):
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 56000,
                    "duration": 3100,
                    "geometry": {"coordinates": [[-87.6298, 41.8781], [-87.70, 42.10], [-87.85, 42.36]]},
                    "legs": [{"summary": "I-94 N"}],
                },
                {
                    "distance": 62000,
                    "duration": 3500,
                    "geometry": {"coordinates": [[-87.6298, 41.8781], [-87.98, 42.12], [-87.85, 42.36]]},
                    "legs": [{"summary": "I-294 N"}],
                },
                {
                    "distance": 66000,
                    "duration": 3800,
                    "geometry": {"coordinates": [[-87.6298, 41.8781], [-87.52, 42.14], [-87.85, 42.36]]},
                    "legs": [{"summary": "US-41 N"}],
                },
            ],
        }
        mock_get.return_value = resp

        result = generate_alternative_routes(self.origin, self.dest, self.departure)
        self.assertEqual(result["returned_count"], 3)
        self.assertTrue(any("ORS_API_KEY" in w for w in result["warnings"]))


class RoutingApiTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("routing.views.search_locations")
    def test_geocode_endpoint_returns_matches(self, mock_search):
        mock_search.return_value = [
            {"display_name": "Chicago, Illinois, US", "short_name": "Chicago, Illinois, US", "lat": 41.8781, "lon": -87.6298}
        ]
        resp = self.client.get("/api/routing/geocode/?q=Chicago")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()["results"]), 1)

    @patch("routing.views.search_locations")
    def test_geocode_endpoint_propagates_timeout_error(self, mock_search):
        mock_search.side_effect = GeocodingError("Location geocoding request timed out.", status_code=504)
        resp = self.client.get("/api/routing/geocode/?q=Chicago")
        self.assertEqual(resp.status_code, 504)
        self.assertIn("timed out", resp.json()["error"])


class GeocodingFallbackTests(SimpleTestCase):
    def setUp(self):
        GEOCODE_CACHE.clear()

    @patch("routing.geocoding.requests.get")
    def test_nominatim_403_falls_back_to_photon(self, mock_get):
        nom_403 = MagicMock()
        nom_403.status_code = 403

        pho_200 = MagicMock()
        pho_200.status_code = 200
        pho_200.json.return_value = {
            "features": [
                {
                    "geometry": {"coordinates": [-87.6298, 41.8781]},
                    "properties": {
                        "name": "Chicago",
                        "state": "Illinois",
                        "country": "United States",
                        "countrycode": "US",
                        "osm_key": "place",
                        "osm_value": "city",
                    },
                }
            ]
        }
        mock_get.side_effect = [nom_403, pho_200]

        results = search_locations("Chicago, IL", limit=1)
        self.assertEqual(len(results), 1)
        self.assertAlmostEqual(results[0]["lat"], 41.8781, places=4)
        self.assertEqual(results[0]["short_name"], "Chicago, Illinois, US")

    @patch("routing.geocoding.requests.get")
    def test_nominatim_629_and_photon_ssl_eof_falls_back_to_open_meteo_geocode(self, mock_get):
        nom_629 = MagicMock()
        nom_629.status_code = 629

        ssl_err = requests.exceptions.SSLError("UNEXPECTED_EOF_WHILE_READING")

        om_200 = MagicMock()
        om_200.status_code = 200
        om_200.json.return_value = {
            "results": [
                {
                    "name": "Rovaniemi",
                    "latitude": 66.49897,
                    "longitude": 25.68867,
                    "country_code": "FI",
                    "country": "Finland",
                    "admin1": "Lapland",
                    "feature_code": "PPLA",
                }
            ]
        }
        mock_get.side_effect = [nom_629, ssl_err, om_200]

        results = search_locations("Rovaniemi, Finland", limit=1)
        self.assertEqual(len(results), 1)
        self.assertAlmostEqual(results[0]["lat"], 66.49897, places=4)
        self.assertAlmostEqual(results[0]["lon"], 25.68867, places=4)
        self.assertEqual(results[0]["short_name"], "Rovaniemi, Lapland, FI")

    @patch("routing.geocoding.requests.get")
    def test_all_geocoders_fail_raises_geocoding_error(self, mock_get):
        nom_403 = MagicMock()
        nom_403.status_code = 403
        pho_503 = MagicMock()
        pho_503.status_code = 503
        om_503 = MagicMock()
        om_503.status_code = 503
        mock_get.side_effect = [nom_403, pho_503, om_503]

        with self.assertRaises(GeocodingError) as ctx:
            search_locations("Milwaukee, WI", limit=1)
        self.assertEqual(ctx.exception.status_code, 502)
