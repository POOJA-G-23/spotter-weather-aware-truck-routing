/**
 * Isolated 6-category simulated weather & load-override dataset for frontend verification.
 * Mirrors the exact JSON contract produced by /api/recommendations/analyze/
 * without altering live Open-Meteo/MET Norway data or backend risk thresholds.
 */

function buildDemoHeatmap(routes, baseDate) {
  const hours = [];
  for (let h = 0; h <= 48; h += 1) {
    const dt = new Date(baseDate.getTime() + h * 3600 * 1000);
    // Simulate hours 46-48 exceeding horizon so unavailable-forecast state can also be inspected
    const available = h <= 45;

    const frameRoutes = routes.map((route) => {
      const pts = route.checkpoints.map((cp) => {
        if (!available || cp.index === 5) {
          return {
            checkpoint_index: cp.index,
            label: cp.label,
            lat: cp.lat,
            lon: cp.lon,
            distance_miles: cp.distance_from_origin_miles,
            forecast_available: false,
            forecast_timestamp: null,
            wind_mph: null,
            rain_in_hr: null,
            snow_in_hr: null,
            temperature_f: null,
            weather_risk: "Unknown",
            load_adjusted_risk: "Unknown",
            risk_score: null,
            color: "#64748b",
            reason: "Weather forecast unavailable for the requested arrival time.",
          };
        }

        // Vary wind smoothly across 0-45h so slider & chart reflect dynamic storm passage
        const baseWind = cp.weather.wind_mph ?? 12;
        const wave = Math.sin((h + cp.index * 2) * 0.25) * 6;
        const wind = Math.max(4, Number((baseWind + wave).toFixed(1)));
        const rain = cp.weather.rain_in_hr ?? 0;
        const snow = cp.weather.snow_in_hr ?? 0;

        let weatherRisk = "Low";
        if (wind >= 55 || rain > 1.0 || snow > 3.0) weatherRisk = "No Travel";
        else if (wind >= 45 || rain >= 0.5 || snow >= 2.0) weatherRisk = "Severe";
        else if (wind >= 35 || rain >= 0.25 || snow >= 1.0) weatherRisk = "High";
        else if (wind >= 25 || rain >= 0.1 || snow >= 0.5) weatherRisk = "Moderate";

        let finalRisk = weatherRisk;
        if (wind >= 45 && wind < 55) finalRisk = "No Travel";
        else if (wind >= 35 && wind < 45 && finalRisk !== "No Travel") finalRisk = "Severe";

        const scoreMap = { Low: 1, Moderate: 2, High: 3, Severe: 4, "No Travel": 5 };
        const colorMap = {
          Low: "#16a34a",
          Moderate: "#eab308",
          High: "#f97316",
          Severe: "#ef4444",
          "No Travel": "#7f1d1d",
        };

        return {
          checkpoint_index: cp.index,
          label: cp.label,
          lat: cp.lat,
          lon: cp.lon,
          distance_miles: cp.distance_from_origin_miles,
          forecast_available: true,
          forecast_timestamp: dt.toISOString(),
          wind_mph: wind,
          rain_in_hr: rain,
          snow_in_hr: snow,
          temperature_f: 77.0,
          weather_risk: weatherRisk,
          load_adjusted_risk: finalRisk,
          risk_score: scoreMap[finalRisk],
          color: colorMap[finalRisk],
          reason: cp.risk.reason,
        };
      });

      return {
        route_id: route.id,
        route_name: route.name,
        points: pts,
      };
    });

    hours.push({
      hour_offset: h,
      timestamp: dt.toISOString(),
      forecast_available: available,
      routes: frameRoutes,
    });
  }

  return {
    base_timestamp: baseDate.toISOString(),
    min_hour: 0,
    max_hour: 48,
    hours,
  };
}

export function createSixCategoryDemoAnalysis() {
  const dep = new Date();
  dep.setMinutes(0, 0, 0);
  dep.setHours(dep.getHours() + 1);
  const eta = (hours) => new Date(dep.getTime() + hours * 3600 * 1000).toISOString();

  const origin = {
    lat: 11.0168,
    lon: 76.9558,
    short_name: "Coimbatore, Tamil Nadu, IN",
    display_name: "Coimbatore, Tamil Nadu, India",
  };
  const destination = {
    lat: 13.0827,
    lon: 80.2707,
    short_name: "Chennai, Tamil Nadu, IN",
    display_name: "Chennai, Tamil Nadu, India",
  };

  const route1 = {
    id: "route-1",
    name: "Route 1",
    summary: "via NH 544 & NH 48 (6-Category Storm Demo)",
    provider: "Simulated Verification Mode",
    distance_miles: 305.0,
    duration_minutes: 360.0,
    estimated_arrival_time: eta(6),
    rank: 3,
    is_recommended: false,
    geometry: [
      [11.0168, 76.9558],
      [11.6643, 78.146],
      [12.1211, 78.1582],
      [12.9165, 79.1325],
      [12.9675, 79.9419],
      [13.0827, 80.2707],
    ],
    checkpoints: [
      {
        index: 0,
        label: "Start: Coimbatore, Tamil Nadu, IN",
        lat: 11.0168,
        lon: 76.9558,
        distance_from_origin_miles: 0,
        segment_miles: 30,
        elapsed_minutes: 0,
        estimated_arrival_time: eta(0),
        weather: {
          forecast_available: true,
          forecast_timestamp: eta(0),
          forecast_status: "Available",
          wind_mph: 12.0,
          rain_in_hr: 0.0,
          snow_in_hr: 0.0,
        },
        risk: {
          wind_risk: "Low",
          rain_risk: "Low",
          snow_risk: "Low",
          weather_risk: "Low",
          load_adjusted_risk: "Low",
          risk_score: 1,
          load_rule_applied: false,
          reason: "All conditions within Low thresholds (wind 12.0 mph, rain 0.00 in/hr, snow 0.00 in/hr).",
          color: "#16a34a",
        },
      },
      {
        index: 1,
        label: "Mile 60 Checkpoint (Salem Corridor)",
        lat: 11.6643,
        lon: 78.146,
        distance_from_origin_miles: 60,
        segment_miles: 60,
        elapsed_minutes: 72,
        estimated_arrival_time: eta(1.2),
        weather: {
          forecast_available: true,
          forecast_timestamp: eta(1),
          forecast_status: "Available",
          wind_mph: 28.5,
          rain_in_hr: 0.0,
          snow_in_hr: 0.0,
        },
        risk: {
          wind_risk: "Moderate",
          rain_risk: "Low",
          snow_risk: "Low",
          weather_risk: "Moderate",
          load_adjusted_risk: "Moderate",
          risk_score: 2,
          load_rule_applied: false,
          reason: "Wind speed 28.5 mph (25-34 mph Moderate band)",
          color: "#eab308",
        },
      },
      {
        index: 2,
        label: "Mile 120 Checkpoint (Dharmapuri Pass)",
        lat: 12.1211,
        lon: 78.1582,
        distance_from_origin_miles: 120,
        segment_miles: 60,
        elapsed_minutes: 144,
        estimated_arrival_time: eta(2.4),
        weather: {
          forecast_available: true,
          forecast_timestamp: eta(2),
          forecast_status: "Available",
          wind_mph: 18.0,
          rain_in_hr: 0.32,
          snow_in_hr: 0.0,
        },
        risk: {
          wind_risk: "Low",
          rain_risk: "High",
          snow_risk: "Low",
          weather_risk: "High",
          load_adjusted_risk: "High",
          risk_score: 3,
          load_rule_applied: false,
          reason: "Rainfall 0.32 in/hr (0.25-0.50 in/hr High band)",
          color: "#f97316",
        },
      },
      {
        index: 3,
        label: "Mile 180 Checkpoint (Vellore Basin)",
        lat: 12.9165,
        lon: 79.1325,
        distance_from_origin_miles: 180,
        segment_miles: 60,
        elapsed_minutes: 216,
        estimated_arrival_time: eta(3.6),
        weather: {
          forecast_available: true,
          forecast_timestamp: eta(4),
          forecast_status: "Available",
          wind_mph: 39.0,
          rain_in_hr: 0.0,
          snow_in_hr: 0.0,
        },
        risk: {
          wind_risk: "High",
          rain_risk: "Low",
          snow_risk: "Low",
          weather_risk: "High",
          load_adjusted_risk: "Severe",
          risk_score: 4,
          load_rule_applied: true,
          reason:
            "Load override: wind 39.0 mph (35-44 mph) with load 42,000 lb (> 40,000 lb) -> Severe; Wind speed 39.0 mph (35-44 mph High band)",
          color: "#ef4444",
        },
      },
      {
        index: 4,
        label: "Mile 240 Checkpoint (Sriperumbudur Approach)",
        lat: 12.9675,
        lon: 79.9419,
        distance_from_origin_miles: 240,
        segment_miles: 62.5,
        elapsed_minutes: 288,
        estimated_arrival_time: eta(4.8),
        weather: {
          forecast_available: true,
          forecast_timestamp: eta(5),
          forecast_status: "Available",
          wind_mph: 47.5,
          rain_in_hr: 0.0,
          snow_in_hr: 0.0,
        },
        risk: {
          wind_risk: "Severe",
          rain_risk: "Low",
          snow_risk: "Low",
          weather_risk: "Severe",
          load_adjusted_risk: "No Travel",
          risk_score: 5,
          load_rule_applied: true,
          reason:
            "Load override: wind 47.5 mph (45-54 mph) with load 42,000 lb (> 30,000 lb) -> No Travel; Wind speed 47.5 mph (45-54 mph Severe band)",
          color: "#7f1d1d",
        },
      },
      {
        index: 5,
        label: "End: Chennai, Tamil Nadu, IN",
        lat: 13.0827,
        lon: 80.2707,
        distance_from_origin_miles: 305,
        segment_miles: 32.5,
        elapsed_minutes: 360,
        estimated_arrival_time: eta(6),
        weather: {
          forecast_available: false,
          forecast_timestamp: null,
          forecast_status: "Weather forecast unavailable for requested arrival time.",
          wind_mph: null,
          rain_in_hr: null,
          snow_in_hr: null,
        },
        risk: {
          wind_risk: "Unknown",
          rain_risk: "Unknown",
          snow_risk: "Unknown",
          weather_risk: "Unknown",
          load_adjusted_risk: "Unknown",
          risk_score: null,
          load_rule_applied: false,
          reason: "Weather forecast unavailable for the requested arrival time.",
          color: "#64748b",
        },
      },
    ],
    metrics: {
      total_distance_miles: 305.0,
      duration_minutes: 360.0,
      checkpoint_count: 6,
      low_risk_miles: 30.0,
      moderate_risk_miles: 60.0,
      high_risk_miles: 60.0,
      severe_risk_miles: 60.0,
      no_travel_miles: 62.5,
      unknown_risk_miles: 32.5,
      no_travel_checkpoints: 1,
      severe_checkpoints: 1,
      high_checkpoints: 1,
      moderate_checkpoints: 1,
      low_checkpoints: 1,
      unknown_checkpoints: 1,
      average_risk_score: 3.0,
      overall_risk: "No Travel",
      overall_color: "#7f1d1d",
      has_no_travel: true,
      is_safe: false,
      safety_status: "Unsafe - No Travel",
    },
  };

  const route2 = {
    id: "route-2",
    name: "Route 2",
    summary: "via NH 79 & NH 38 (Moderate/High)",
    provider: "Simulated Verification Mode",
    distance_miles: 322.0,
    duration_minutes: 395.0,
    estimated_arrival_time: eta(6.6),
    rank: 2,
    is_recommended: false,
    geometry: [
      [11.0168, 76.9558],
      [11.73, 78.96],
      [12.2253, 79.0747],
      [13.0827, 80.2707],
    ],
    checkpoints: [
      {
        index: 0,
        label: "Start: Coimbatore, Tamil Nadu, IN",
        lat: 11.0168,
        lon: 76.9558,
        distance_from_origin_miles: 0,
        segment_miles: 80,
        elapsed_minutes: 0,
        estimated_arrival_time: eta(0),
        weather: { forecast_available: true, forecast_timestamp: eta(0), wind_mph: 14.0, rain_in_hr: 0.0, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Low", rain_risk: "Low", snow_risk: "Low",
          weather_risk: "Low", load_adjusted_risk: "Low", risk_score: 1, load_rule_applied: false,
          reason: "All conditions within Low thresholds (wind 14.0 mph, rain 0.00 in/hr, snow 0.00 in/hr).",
          color: "#16a34a",
        },
      },
      {
        index: 1,
        label: "Mile 160 Checkpoint (Kallakurichi)",
        lat: 11.73,
        lon: 78.96,
        distance_from_origin_miles: 160,
        segment_miles: 120,
        elapsed_minutes: 195,
        estimated_arrival_time: eta(3.25),
        weather: { forecast_available: true, forecast_timestamp: eta(3), wind_mph: 27.0, rain_in_hr: 0.3, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Moderate", rain_risk: "High", snow_risk: "Low",
          weather_risk: "High", load_adjusted_risk: "High", risk_score: 3, load_rule_applied: false,
          reason: "Wind speed 27.0 mph (25-34 mph Moderate band); Rainfall 0.30 in/hr (0.25-0.50 in/hr High band)",
          color: "#f97316",
        },
      },
      {
        index: 2,
        label: "End: Chennai, Tamil Nadu, IN",
        lat: 13.0827,
        lon: 80.2707,
        distance_from_origin_miles: 322,
        segment_miles: 122,
        elapsed_minutes: 395,
        estimated_arrival_time: eta(6.6),
        weather: { forecast_available: true, forecast_timestamp: eta(7), wind_mph: 26.0, rain_in_hr: 0.05, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Moderate", rain_risk: "Low", snow_risk: "Low",
          weather_risk: "Moderate", load_adjusted_risk: "Moderate", risk_score: 2, load_rule_applied: false,
          reason: "Wind speed 26.0 mph (25-34 mph Moderate band)",
          color: "#eab308",
        },
      },
    ],
    metrics: {
      total_distance_miles: 322.0,
      duration_minutes: 395.0,
      checkpoint_count: 3,
      low_risk_miles: 80.0,
      moderate_risk_miles: 122.0,
      high_risk_miles: 120.0,
      severe_risk_miles: 0.0,
      no_travel_miles: 0.0,
      unknown_risk_miles: 0.0,
      no_travel_checkpoints: 0,
      severe_checkpoints: 0,
      high_checkpoints: 1,
      moderate_checkpoints: 1,
      low_checkpoints: 1,
      unknown_checkpoints: 0,
      average_risk_score: 2.0,
      overall_risk: "High",
      overall_color: "#f97316",
      has_no_travel: false,
      is_safe: false,
      safety_status: "Caution - High Risk",
    },
  };

  const route3 = {
    id: "route-3",
    name: "Route 3",
    summary: "via NH 44 & NH 132 (Safest Corridor)",
    provider: "Simulated Verification Mode",
    distance_miles: 338.0,
    duration_minutes: 410.0,
    estimated_arrival_time: eta(6.8),
    rank: 1,
    is_recommended: true,
    geometry: [
      [11.0168, 76.9558],
      [10.7905, 78.7047],
      [11.9416, 79.8083],
      [13.0827, 80.2707],
    ],
    checkpoints: [
      {
        index: 0,
        label: "Start: Coimbatore, Tamil Nadu, IN",
        lat: 11.0168,
        lon: 76.9558,
        distance_from_origin_miles: 0,
        segment_miles: 110,
        elapsed_minutes: 0,
        estimated_arrival_time: eta(0),
        weather: { forecast_available: true, forecast_timestamp: eta(0), wind_mph: 11.0, rain_in_hr: 0.0, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Low", rain_risk: "Low", snow_risk: "Low",
          weather_risk: "Low", load_adjusted_risk: "Low", risk_score: 1, load_rule_applied: false,
          reason: "All conditions within Low thresholds (wind 11.0 mph, rain 0.00 in/hr, snow 0.00 in/hr).",
          color: "#16a34a",
        },
      },
      {
        index: 1,
        label: "Mile 170 Checkpoint (Tiruchirappalli)",
        lat: 10.7905,
        lon: 78.7047,
        distance_from_origin_miles: 170,
        segment_miles: 120,
        elapsed_minutes: 205,
        estimated_arrival_time: eta(3.4),
        weather: { forecast_available: true, forecast_timestamp: eta(3), wind_mph: 26.5, rain_in_hr: 0.0, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Moderate", rain_risk: "Low", snow_risk: "Low",
          weather_risk: "Moderate", load_adjusted_risk: "Moderate", risk_score: 2, load_rule_applied: false,
          reason: "Wind speed 26.5 mph (25-34 mph Moderate band)",
          color: "#eab308",
        },
      },
      {
        index: 2,
        label: "End: Chennai, Tamil Nadu, IN",
        lat: 13.0827,
        lon: 80.2707,
        distance_from_origin_miles: 338,
        segment_miles: 108,
        elapsed_minutes: 410,
        estimated_arrival_time: eta(6.8),
        weather: { forecast_available: true, forecast_timestamp: eta(7), wind_mph: 16.0, rain_in_hr: 0.0, snow_in_hr: 0.0 },
        risk: {
          wind_risk: "Low", rain_risk: "Low", snow_risk: "Low",
          weather_risk: "Low", load_adjusted_risk: "Low", risk_score: 1, load_rule_applied: false,
          reason: "All conditions within Low thresholds (wind 16.0 mph, rain 0.00 in/hr, snow 0.00 in/hr).",
          color: "#16a34a",
        },
      },
    ],
    metrics: {
      total_distance_miles: 338.0,
      duration_minutes: 410.0,
      checkpoint_count: 3,
      low_risk_miles: 218.0,
      moderate_risk_miles: 120.0,
      high_risk_miles: 0.0,
      severe_risk_miles: 0.0,
      no_travel_miles: 0.0,
      unknown_risk_miles: 0.0,
      no_travel_checkpoints: 0,
      severe_checkpoints: 0,
      high_checkpoints: 0,
      moderate_checkpoints: 1,
      low_checkpoints: 2,
      unknown_checkpoints: 0,
      average_risk_score: 1.33,
      overall_risk: "Moderate",
      overall_color: "#eab308",
      has_no_travel: false,
      is_safe: true,
      safety_status: "Acceptable - Moderate Risk",
    },
  };

  const routes = [route1, route2, route3];
  return {
    isDemo: true,
    query: {
      origin,
      destination,
      departure_datetime: dep.toISOString(),
      load_weight_lb: 42000,
      checkpoint_interval_miles: 25,
    },
    routing_meta: {
      requested_count: 3,
      returned_count: 3,
      warnings: [
        "Verification Demo Mode: Displaying simulated weather & load-override data for all 6 risk categories (Low, Moderate, High, Severe, No Travel, Unknown). Live weather API data is unchanged.",
      ],
    },
    routes,
    recommendation: {
      recommended_route_id: "route-3",
      recommended_route_name: "Route 3",
      all_routes_unsafe: false,
      recommended_route_safe: true,
      safety_status: "Acceptable - Moderate Risk",
      headline: "Recommended: Route 3 (via NH 44 & NH 132 (Safest Corridor))",
      explanation:
        "Selected by lexicographic safety priority: 0 No Travel checkpoints, 0 Severe-risk miles, 0 High-risk miles, average risk score 1.33, and 410.0 min travel time. (Route 1 is currently selected below to showcase all 6 risk categories.)",
    },
    heatmap: buildDemoHeatmap(routes, dep),
  };
}
