"""Unit and boundary-value tests for weather risk classification and load rules."""

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from risk_engine.classifier import (
    RISK_HIGH,
    RISK_LOW,
    RISK_MODERATE,
    RISK_NO_TRAVEL,
    RISK_SEVERE,
    RISK_UNKNOWN,
    classify_rain_risk,
    classify_snow_risk,
    classify_wind_risk,
    evaluate_checkpoint_risk,
)


class WindClassificationBoundaryTests(SimpleTestCase):
    def test_wind_boundaries(self):
        cases = [
            (0.0, RISK_LOW),
            (24.99, RISK_LOW),
            (25.0, RISK_MODERATE),
            (34.0, RISK_MODERATE),
            (34.99, RISK_MODERATE),
            (35.0, RISK_HIGH),
            (44.0, RISK_HIGH),
            (44.99, RISK_HIGH),
            (45.0, RISK_SEVERE),
            (54.0, RISK_SEVERE),
            (54.99, RISK_SEVERE),
            (55.0, RISK_NO_TRAVEL),
            (80.0, RISK_NO_TRAVEL),
        ]
        for wind, expected in cases:
            level, _ = classify_wind_risk(wind)
            self.assertEqual(level, expected, f"Failed for wind={wind} mph")

    def test_negative_wind_raises(self):
        with self.assertRaises(ValueError):
            classify_wind_risk(-1.0)


class RainClassificationBoundaryTests(SimpleTestCase):
    def test_rain_boundaries(self):
        cases = [
            (0.0, RISK_LOW),
            (0.099, RISK_LOW),
            (0.10, RISK_MODERATE),
            (0.249, RISK_MODERATE),
            (0.25, RISK_HIGH),
            (0.499, RISK_HIGH),
            (0.50, RISK_SEVERE),
            (1.00, RISK_SEVERE),
            (1.001, RISK_NO_TRAVEL),
        ]
        for rain, expected in cases:
            level, _ = classify_rain_risk(rain)
            self.assertEqual(level, expected, f"Failed for rain={rain} in/hr")


class SnowClassificationBoundaryTests(SimpleTestCase):
    def test_snow_boundaries(self):
        cases = [
            (0.0, RISK_LOW),
            (0.49, RISK_LOW),
            (0.5, RISK_MODERATE),
            (0.99, RISK_MODERATE),
            (1.0, RISK_HIGH),
            (1.99, RISK_HIGH),
            (2.0, RISK_SEVERE),
            (3.0, RISK_SEVERE),
            (3.01, RISK_NO_TRAVEL),
        ]
        for snow, expected in cases:
            level, _ = classify_snow_risk(snow)
            self.assertEqual(level, expected, f"Failed for snow={snow} in/hr")


class LoadBasedRiskRuleTests(SimpleTestCase):
    def test_wind_55_plus_no_travel_for_any_load(self):
        res_light = evaluate_checkpoint_risk(55.0, 0.0, 0.0, load_weight_lb=5000)
        res_empty = evaluate_checkpoint_risk(62.0, 0.0, 0.0, load_weight_lb=0)
        self.assertEqual(res_light.load_adjusted_risk, RISK_NO_TRAVEL)
        self.assertEqual(res_empty.load_adjusted_risk, RISK_NO_TRAVEL)

    def test_wind_45_to_54_with_load_over_30000_escalates_to_no_travel(self):
        # Exactly 30,000 lb does NOT trigger (> 30,000 lb required)
        at_limit = evaluate_checkpoint_risk(48.0, 0.0, 0.0, load_weight_lb=30000)
        self.assertEqual(at_limit.weather_risk, RISK_SEVERE)
        self.assertEqual(at_limit.load_adjusted_risk, RISK_SEVERE)
        self.assertFalse(at_limit.load_rule_applied)

        over_limit = evaluate_checkpoint_risk(48.0, 0.0, 0.0, load_weight_lb=30001)
        self.assertEqual(over_limit.weather_risk, RISK_SEVERE)
        self.assertEqual(over_limit.load_adjusted_risk, RISK_NO_TRAVEL)
        self.assertTrue(over_limit.load_rule_applied)
        self.assertIn("30,000", over_limit.reason)

    def test_wind_35_to_44_with_load_over_40000_escalates_to_severe(self):
        at_limit = evaluate_checkpoint_risk(40.0, 0.0, 0.0, load_weight_lb=40000)
        self.assertEqual(at_limit.load_adjusted_risk, RISK_HIGH)
        self.assertFalse(at_limit.load_rule_applied)

        over_limit = evaluate_checkpoint_risk(40.0, 0.0, 0.0, load_weight_lb=42000)
        self.assertEqual(over_limit.weather_risk, RISK_HIGH)
        self.assertEqual(over_limit.load_adjusted_risk, RISK_SEVERE)
        self.assertTrue(over_limit.load_rule_applied)
        self.assertIn("40,000", over_limit.reason)

    def test_load_rule_never_downgrades_higher_precip_risk(self):
        res = evaluate_checkpoint_risk(38.0, 1.25, 0.0, load_weight_lb=45000)
        self.assertEqual(res.weather_risk, RISK_NO_TRAVEL)
        self.assertEqual(res.load_adjusted_risk, RISK_NO_TRAVEL)

    def test_missing_forecast_returns_unknown(self):
        res = evaluate_checkpoint_risk(None, None, None, load_weight_lb=35000, forecast_available=False)
        self.assertEqual(res.load_adjusted_risk, RISK_UNKNOWN)
        self.assertIsNone(res.risk_score)
        self.assertIn("unavailable", res.reason.lower())

    def test_exact_load_threshold_edges(self):
        # 45 mph + 30,000 lb -> Severe; 45 mph + 30,000.1 lb -> No Travel
        self.assertEqual(evaluate_checkpoint_risk(45.0, 0.0, 0.0, 30000.0).load_adjusted_risk, RISK_SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(45.0, 0.0, 0.0, 30000.1).load_adjusted_risk, RISK_NO_TRAVEL)
        self.assertEqual(evaluate_checkpoint_risk(54.9, 0.0, 0.0, 30000.1).load_adjusted_risk, RISK_NO_TRAVEL)

        # 35 mph + 40,000 lb -> High; 35 mph + 40,000.1 lb -> Severe
        self.assertEqual(evaluate_checkpoint_risk(35.0, 0.0, 0.0, 40000.0).load_adjusted_risk, RISK_HIGH)
        self.assertEqual(evaluate_checkpoint_risk(35.0, 0.0, 0.0, 40000.1).load_adjusted_risk, RISK_SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(44.9, 0.0, 0.0, 40000.1).load_adjusted_risk, RISK_SEVERE)


class RiskEngineApiTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_risk_classify_and_rules_endpoints(self):
        rules_resp = self.client.get("/api/risk/rules/")
        self.assertEqual(rules_resp.status_code, 200)
        self.assertIn("thresholds", rules_resp.json())

        classify_resp = self.client.post(
            "/api/risk/classify/",
            data={"wind_mph": 48.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0, "load_weight_lb": 35000},
            format="json",
        )
        self.assertEqual(classify_resp.status_code, 200)
        self.assertEqual(classify_resp.json()["weather_risk"], RISK_SEVERE)
        self.assertEqual(classify_resp.json()["load_adjusted_risk"], RISK_NO_TRAVEL)
        self.assertTrue(classify_resp.json()["load_rule_applied"])
