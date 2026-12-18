import React, { useEffect, useMemo, useState } from "react";
import {
  Compass,
  Route,
  CloudSun,
  ShieldCheck,
  FlaskConical,
  X,
  Wind,
  Gauge,
} from "lucide-react";
import RouteInputForm from "../components/RouteInputForm";
import RecommendationBanner from "../components/RecommendationBanner";
import RouteComparisonCards from "../components/RouteComparisonCards";
import RouteMap from "../components/RouteMap";
import WeatherHeatmapPanel from "../components/WeatherHeatmapPanel";
import CheckpointTable from "../components/CheckpointTable";
import { analyzeRoutes } from "../services/api";
import { createSixCategoryDemoAnalysis } from "../data/simulatedRiskDemo";

export default function DashboardPage({ telemetryRequestId = 0 }) {
  const [loading, setLoading] = useState(false);
  const [apiError, setApiError] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [sliderHour, setSliderHour] = useState(0);
  const [focusedCheckpoint, setFocusedCheckpoint] = useState(null);
  const [telemetryHighlighted, setTelemetryHighlighted] = useState(false);

  useEffect(() => {
    if (!telemetryRequestId) return;
    const target = document.getElementById("weather-telemetry");
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
      if (typeof target.focus === "function") {
        target.focus({ preventScroll: true });
      }
    }
    setTelemetryHighlighted(true);
    const timer = setTimeout(() => setTelemetryHighlighted(false), 1800);
    return () => clearTimeout(timer);
  }, [telemetryRequestId]);

  const handleAnalyze = async (payload) => {
    setLoading(true);
    setApiError(null);
    try {
      const data = await analyzeRoutes(payload);
      setAnalysis(data);
      setSelectedRouteId(data.recommendation?.recommended_route_id || data.routes?.[0]?.id || null);
      setSliderHour(0);
      setFocusedCheckpoint(null);
    } catch (err) {
      setApiError(err.message || "Unexpected error while analyzing routes.");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSixCategoryDemo = () => {
    const demo = createSixCategoryDemoAnalysis();
    setApiError(null);
    setAnalysis(demo);
    setSelectedRouteId("route-1");
    setSliderHour(0);
    setFocusedCheckpoint(null);
  };

  const handleExitDemo = () => {
    setAnalysis(null);
    setSelectedRouteId(null);
    setSliderHour(0);
    setFocusedCheckpoint(null);
  };

  const selectedRoute = useMemo(() => {
    if (!analysis?.routes) return null;
    return analysis.routes.find((r) => r.id === selectedRouteId) || analysis.routes[0];
  }, [analysis, selectedRouteId]);

  const currentHeatmapFrame = useMemo(() => {
    if (!analysis?.heatmap?.hours) return null;
    return analysis.heatmap.hours[sliderHour] || analysis.heatmap.hours[0];
  }, [analysis, sliderHour]);

  return (
    <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-7 pb-12 space-y-6">
      {/* Editorial Hero Section */}
      <section className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4 text-white px-1">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-sky-300/25 backdrop-blur-md text-[11px] font-bold uppercase tracking-[0.16em] text-sky-200 mb-2.5">
            <CloudSun className="w-3.5 h-3.5 text-sky-300" />
            Weather Intelligence &amp; Smart Fleet Dispatch
          </div>
          <h2 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-white leading-tight">
            Route Heavy Freight Around Severe Weather Before Dispatch
          </h2>
          <p className="text-xs sm:text-sm text-sky-100/85 mt-1.5 leading-relaxed">
            Compare three real HGV corridors against arrival-time wind, rain, and snow forecasts adjusted for cargo weight.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2.5 shrink-0">
          <div className="rounded-xl spotter-dark-glass px-3.5 py-2.5">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-sky-200">
              <Route className="w-3.5 h-3.5 text-sky-300" />
              Corridors
            </div>
            <p className="font-display text-sm font-bold text-white mt-0.5">3 HGV Paths</p>
          </div>
          <div className="rounded-xl spotter-dark-glass px-3.5 py-2.5">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-sky-200">
              <Wind className="w-3.5 h-3.5 text-sky-300" />
              Forecast
            </div>
            <p className="font-display text-sm font-bold text-white mt-0.5">ETA + 48h</p>
          </div>
          <div className="rounded-xl spotter-dark-glass px-3.5 py-2.5">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-sky-200">
              <Gauge className="w-3.5 h-3.5 text-sky-300" />
              Safety
            </div>
            <p className="font-display text-sm font-bold text-white mt-0.5">Load Rules</p>
          </div>
        </div>
      </section>

      <RouteInputForm
        onAnalyze={handleAnalyze}
        onLoadDemo={handleLoadSixCategoryDemo}
        loading={loading}
        apiError={apiError}
      />

      {analysis?.isDemo && (
        <div className="rounded-2xl spotter-dark-glass text-white px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs">
          <div className="flex items-center gap-2.5">
            <FlaskConical className="w-4 h-4 text-sky-300 shrink-0" />
            <span>
              <strong>Simulated 6-Category Verification Mode:</strong> Inspecting{" "}
              <strong>Route 1</strong> with Low, Moderate, High, Severe, No Travel, and Unknown checkpoints. Click{" "}
              <strong>Analyze Routes</strong> anytime for live API weather.
            </span>
          </div>
          <button
            type="button"
            onClick={handleExitDemo}
            className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-white/15 hover:bg-white/25 text-white font-semibold shrink-0 self-start sm:self-auto transition"
          >
            <X className="w-3.5 h-3.5" />
            Clear Demo
          </button>
        </div>
      )}

      {loading && (
        <div
          id="weather-telemetry"
          tabIndex={-1}
          className={`spotter-panel p-10 text-center scroll-mt-24 focus:outline-none ${
            telemetryHighlighted ? "ring-2 ring-sky-400" : ""
          }`}
        >
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-sky-50 border border-sky-200 text-sky-600 mb-3.5 animate-pulse">
            <Compass className="w-7 h-7" />
          </div>
          <h3 className="font-display text-base font-bold text-[#071a36]">
            Generating Alternative Truck Routes &amp; Sampling Arrival-Time Weather...
          </h3>
          <p className="text-xs text-slate-500 mt-1.5 max-w-md mx-auto">
            Evaluating driving corridors, interpolating mile checkpoints, matching hourly forecasts to ETAs, and applying load-weight safety rules.
          </p>
        </div>
      )}

      {!loading && !analysis && (
        <section
          id="weather-telemetry"
          tabIndex={-1}
          className={`spotter-panel p-8 md:p-12 text-center scroll-mt-24 transition-shadow duration-300 focus:outline-none ${
            telemetryHighlighted ? "ring-2 ring-sky-400 shadow-[0_0_0_4px_rgba(56,189,248,0.2)]" : ""
          }`}
        >
          <div className="max-w-xl mx-auto space-y-3.5">
            <div className="flex justify-center gap-3">
              <div className="p-3 rounded-2xl bg-sky-50 border border-sky-100 text-sky-600">
                <Route className="w-6 h-6" />
              </div>
              <div className="p-3 rounded-2xl bg-sky-50 border border-sky-100 text-sky-600">
                <CloudSun className="w-6 h-6" />
              </div>
              <div className="p-3 rounded-2xl bg-sky-50 border border-sky-100 text-sky-600">
                <ShieldCheck className="w-6 h-6" />
              </div>
            </div>
            <h3 className="font-display text-lg font-bold text-[#071a36]">
              Ready to Evaluate Truck Corridor Weather Risks
            </h3>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              Enter your origin, destination, scheduled departure, cargo weight, and checkpoint interval above, then click{" "}
              <strong className="text-sky-700">Analyze Routes</strong>. Spotter generates up to 3 alternative corridors, evaluates arrival-time weather at every checkpoint, applies cargo-weight wind overrides, and recommends the safest dispatch route.
            </p>
            {telemetryHighlighted && (
              <p className="text-xs font-semibold text-sky-700 bg-sky-50 border border-sky-200 rounded-xl px-3.5 py-2 inline-block">
                Enter an origin and destination above and click Analyze Routes (or load the 6-Category Risk Demo) to view live weather &amp; HGV telemetry.
              </p>
            )}
          </div>
        </section>
      )}

      {!loading && analysis && (
        <div className="space-y-6">
          <RecommendationBanner
            recommendation={analysis.recommendation}
            routes={analysis.routes}
            routingMeta={analysis.routing_meta}
          />

          <RouteComparisonCards
            routes={analysis.routes}
            selectedRouteId={selectedRoute?.id}
            onSelectRoute={setSelectedRouteId}
          />

          <RouteMap
            routes={analysis.routes}
            origin={analysis.query?.origin}
            destination={analysis.query?.destination}
            selectedRouteId={selectedRoute?.id}
            onSelectRoute={setSelectedRouteId}
            heatmapFrame={currentHeatmapFrame}
            focusedCheckpoint={focusedCheckpoint}
          />

          <WeatherHeatmapPanel
            heatmap={analysis.heatmap}
            selectedRouteId={selectedRoute?.id}
            sliderHour={sliderHour}
            onSliderChange={setSliderHour}
            highlighted={telemetryHighlighted}
          />

          <CheckpointTable
            route={selectedRoute}
            onFocusCheckpoint={(cp) => setFocusedCheckpoint({ ...cp, _ts: Date.now() })}
          />
        </div>
      )}
    </main>
  );
}
