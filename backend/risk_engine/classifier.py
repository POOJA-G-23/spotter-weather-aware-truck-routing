"""Weather risk classification and truck load-based override engine.

Boundary Convention (non-overlapping continuous intervals):
-----------------------------------------------------------
Wind speed (mph):
  - Low:       [0, 25)      -> wind < 25
  - Moderate:  [25, 35)     -> 25 <= wind < 35   (covers 25-34 mph including decimals)
  - High:      [35, 45)     -> 35 <= wind < 45   (covers 35-44 mph including decimals)
  - Severe:    [45, 55)     -> 45 <= wind < 55   (covers 45-54 mph including decimals)
  - No Travel: [55, inf)    -> wind >= 55

Rainfall intensity (in/hr):
  - Low:       [0, 0.10)    -> rain < 0.10
  - Moderate:  [0.10, 0.25) -> 0.10 <= rain < 0.25
  - High:      [0.25, 0.50) -> 0.25 <= rain < 0.50
  - Severe:    [0.50, 1.00] -> 0.50 <= rain <= 1.00
  - No Travel: (1.00, inf)  -> rain > 1.00

Snowfall intensity (in/hr):
  - Low:       [0, 0.5)     -> snow < 0.5
  - Moderate:  [0.5, 1.0)   -> 0.5 <= snow < 1.0
  - High:      [1.0, 2.0)   -> 1.0 <= snow < 2.0
  - Severe:    [2.0, 3.0]   -> 2.0 <= snow <= 3.0
  - No Travel: (3.0, inf)   -> snow > 3.0

Load-Based Risk Rules:
----------------------
  1. Wind >= 55 mph -> No Travel for any load.
  2. 45 <= Wind < 55 mph AND truck load > 30,000 lb -> No Travel.
  3. 35 <= Wind < 45 mph AND truck load > 40,000 lb -> Severe.
Load rules escalate risk and never downgrade an already higher precipitation risk.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

RISK_LOW = "Low"
RISK_MODERATE = "Moderate"
RISK_HIGH = "High"
RISK_SEVERE = "Severe"
RISK_NO_TRAVEL = "No Travel"
RISK_UNKNOWN = "Unknown"

RISK_LEVELS = [RISK_LOW, RISK_MODERATE, RISK_HIGH, RISK_SEVERE, RISK_NO_TRAVEL]

RISK_RANK = {
    RISK_LOW: 1,
    RISK_MODERATE: 2,
    RISK_HIGH: 3,
    RISK_SEVERE: 4,
    RISK_NO_TRAVEL: 5,
}

RISK_COLORS = {
    RISK_LOW: "#16a34a",       # Green
    RISK_MODERATE: "#eab308",  # Yellow
    RISK_HIGH: "#f97316",      # Orange
    RISK_SEVERE: "#ef4444",    # Red
    RISK_NO_TRAVEL: "#7f1d1d", # Dark Red
    RISK_UNKNOWN: "#64748b",   # Slate
}

BOUNDARY_CONVENTION_DOC = {
    "wind_mph": {
        "Low": "< 25",
        "Moderate": "25 to < 35",
        "High": "35 to < 45",
        "Severe": "45 to < 55",
        "No Travel": ">= 55",
    },
    "rain_in_hr": {
        "Low": "< 0.10",
        "Moderate": "0.10 to < 0.25",
        "High": "0.25 to < 0.50",
        "Severe": "0.50 to <= 1.00",
        "No Travel": "> 1.00",
    },
    "snow_in_hr": {
        "Low": "< 0.5",
        "Moderate": "0.5 to < 1.0",
        "High": "1.0 to < 2.0",
        "Severe": "2.0 to <= 3.0",
        "No Travel": "> 3.0",
    },
    "note": (
        "Half-open lower-inclusive intervals [low, high) resolve overlapping thresholds "
        "consistently (e.g., 0.25 in/hr rain -> High, 1.0 in/hr snow -> High), while "
        "Severe upper bounds (1.00 in/hr rain, 3.0 in/hr snow) are inclusive so No Travel "
        "remains strictly '>' as specified."
    ),
}


def _validate_non_negative(name: str, value: float) -> float:
    if value is None:
        raise ValueError(f"{name} must not be None")
    numeric = float(value)
    if numeric < 0:
        raise ValueError(f"{name} cannot be negative (received {numeric})")
    return numeric


def classify_wind_risk(wind_mph: float) -> tuple[str, str]:
    """Classify base wind risk and return (risk_level, reason)."""
    w = _validate_non_negative("wind_mph", wind_mph)
    if w >= 55.0:
        return RISK_NO_TRAVEL, f"Wind speed {w:.1f} mph (>= 55 mph threshold)"
    if w >= 45.0:
        return RISK_SEVERE, f"Wind speed {w:.1f} mph (45-54 mph Severe band)"
    if w >= 35.0:
        return RISK_HIGH, f"Wind speed {w:.1f} mph (35-44 mph High band)"
    if w >= 25.0:
        return RISK_MODERATE, f"Wind speed {w:.1f} mph (25-34 mph Moderate band)"
    return RISK_LOW, f"Wind speed {w:.1f} mph (< 25 mph)"


def classify_rain_risk(rain_in_hr: float) -> tuple[str, str]:
    """Classify rainfall intensity risk (in/hr) and return (risk_level, reason)."""
    r = _validate_non_negative("rain_in_hr", rain_in_hr)
    if r > 1.00:
        return RISK_NO_TRAVEL, f"Rainfall {r:.2f} in/hr (> 1.00 in/hr threshold)"
    if r >= 0.50:
        return RISK_SEVERE, f"Rainfall {r:.2f} in/hr (0.50-1.00 in/hr Severe band)"
    if r >= 0.25:
        return RISK_HIGH, f"Rainfall {r:.2f} in/hr (0.25-0.50 in/hr High band)"
    if r >= 0.10:
        return RISK_MODERATE, f"Rainfall {r:.2f} in/hr (0.10-0.25 in/hr Moderate band)"
    return RISK_LOW, f"Rainfall {r:.2f} in/hr (< 0.10 in/hr)"


def classify_snow_risk(snow_in_hr: float) -> tuple[str, str]:
    """Classify snowfall intensity risk (in/hr) and return (risk_level, reason)."""
    s = _validate_non_negative("snow_in_hr", snow_in_hr)
    if s > 3.0:
        return RISK_NO_TRAVEL, f"Snowfall {s:.2f} in/hr (> 3.0 in/hr threshold)"
    if s >= 2.0:
        return RISK_SEVERE, f"Snowfall {s:.2f} in/hr (2.0-3.0 in/hr Severe band)"
    if s >= 1.0:
        return RISK_HIGH, f"Snowfall {s:.2f} in/hr (1.0-2.0 in/hr High band)"
    if s >= 0.5:
        return RISK_MODERATE, f"Snowfall {s:.2f} in/hr (0.5-1.0 in/hr Moderate band)"
    return RISK_LOW, f"Snowfall {s:.2f} in/hr (< 0.5 in/hr)"


def max_risk(*risks: str) -> str:
    """Return the highest risk level among provided valid risk levels."""
    valid = [r for r in risks if r in RISK_RANK]
    if not valid:
        return RISK_UNKNOWN
    return max(valid, key=lambda r: RISK_RANK[r])


@dataclass(frozen=True)
class RiskEvaluation:
    wind_risk: str
    rain_risk: str
    snow_risk: str
    weather_risk: str
    load_adjusted_risk: str
    risk_score: int | None
    load_rule_applied: bool
    reason: str
    reasons: list[str]
    color: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "wind_risk": self.wind_risk,
            "rain_risk": self.rain_risk,
            "snow_risk": self.snow_risk,
            "weather_risk": self.weather_risk,
            "load_adjusted_risk": self.load_adjusted_risk,
            "risk_score": self.risk_score,
            "load_rule_applied": self.load_rule_applied,
            "reason": self.reason,
            "reasons": self.reasons,
            "color": self.color,
        }


def evaluate_checkpoint_risk(
    wind_mph: float | None,
    rain_in_hr: float | None,
    snow_in_hr: float | None,
    load_weight_lb: float,
    forecast_available: bool = True,
) -> RiskEvaluation:
    """Evaluate weather risk and apply truck load-weight rules for a single checkpoint."""
    load_lb = _validate_non_negative("load_weight_lb", load_weight_lb)

    if not forecast_available or wind_mph is None or rain_in_hr is None or snow_in_hr is None:
        return RiskEvaluation(
            wind_risk=RISK_UNKNOWN,
            rain_risk=RISK_UNKNOWN,
            snow_risk=RISK_UNKNOWN,
            weather_risk=RISK_UNKNOWN,
            load_adjusted_risk=RISK_UNKNOWN,
            risk_score=None,
            load_rule_applied=False,
            reason="Weather forecast unavailable for the requested arrival time.",
            reasons=["Weather forecast unavailable for the requested arrival time."],
            color=RISK_COLORS[RISK_UNKNOWN],
        )

    wind_val = max(0.0, float(wind_mph))
    rain_val = max(0.0, float(rain_in_hr))
    snow_val = max(0.0, float(snow_in_hr))

    wind_risk, wind_reason = classify_wind_risk(wind_val)
    rain_risk, rain_reason = classify_rain_risk(rain_val)
    snow_risk, snow_reason = classify_snow_risk(snow_val)

    weather_risk = max_risk(wind_risk, rain_risk, snow_risk)

    # Apply load-based wind rules
    load_wind_risk = wind_risk
    load_reasons: list[str] = []
    load_rule_applied = False

    if wind_val >= 55.0:
        load_wind_risk = RISK_NO_TRAVEL
        load_reasons.append(
            f"Wind {wind_val:.1f} mph (>= 55 mph) triggers No Travel for any load"
        )
    elif 45.0 <= wind_val < 55.0 and load_lb > 30000.0:
        load_wind_risk = RISK_NO_TRAVEL
        load_rule_applied = True
        load_reasons.append(
            f"Load override: wind {wind_val:.1f} mph (45-54 mph) with load {load_lb:,.0f} lb (> 30,000 lb) -> No Travel"
        )
    elif 35.0 <= wind_val < 45.0 and load_lb > 40000.0:
        load_wind_risk = RISK_SEVERE
        load_rule_applied = True
        load_reasons.append(
            f"Load override: wind {wind_val:.1f} mph (35-44 mph) with load {load_lb:,.0f} lb (> 40,000 lb) -> Severe"
        )

    final_risk = max_risk(weather_risk, load_wind_risk)
    if final_risk == weather_risk and load_wind_risk == weather_risk:
        # Even if precipitation matched or exceeded, note if load rule was technically triggered
        pass

    reasons: list[str] = []
    if load_reasons:
        reasons.extend(load_reasons)

    # Include the weather drivers matching the final or base severity
    if RISK_RANK[wind_risk] >= RISK_RANK[RISK_MODERATE] or weather_risk == RISK_LOW:
        reasons.append(wind_reason)
    if RISK_RANK[rain_risk] >= RISK_RANK[RISK_MODERATE]:
        reasons.append(rain_reason)
    if RISK_RANK[snow_risk] >= RISK_RANK[RISK_MODERATE]:
        reasons.append(snow_reason)

    if weather_risk == RISK_LOW and not load_reasons:
        summary_reason = (
            f"All conditions within Low thresholds (wind {wind_val:.1f} mph, "
            f"rain {rain_val:.2f} in/hr, snow {snow_val:.2f} in/hr)."
        )
        reasons = [summary_reason]
    else:
        # Deduplicate while preserving order
        seen: set[str] = set()
        deduped: list[str] = []
        for item in reasons:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        reasons = deduped
        summary_reason = "; ".join(reasons)

    return RiskEvaluation(
        wind_risk=wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        weather_risk=weather_risk,
        load_adjusted_risk=final_risk,
        risk_score=RISK_RANK[final_risk],
        load_rule_applied=load_rule_applied,
        reason=summary_reason,
        reasons=reasons,
        color=RISK_COLORS[final_risk],
    )
