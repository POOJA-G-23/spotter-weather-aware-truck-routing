import React, { useEffect, useMemo, useState } from "react";
import { Play, Pause, AlertTriangle, Clock, Wind, CloudRain, CloudSnow, Thermometer, Activity } from "lucide-react";
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from "recharts";
import RiskBadge from "./RiskBadge";
import WeatherConditionIcon from "./WeatherConditionIcon";
import { formatDateTime, getRiskStyle } from "../utils/riskUtils";

export function formatTemperatureF(tempF) {
  if (tempF === null || tempF === undefined || tempF === "" || Number.isNaN(Number(tempF))) {
    return "N/A";
  }
  return `${tempF}°F`;
}

export default function WeatherHeatmapPanel({
  heatmap,
  selectedRouteId,
  sliderHour,
  onSliderChange,
  highlighted = false,
}) {
  const [playing, setPlaying] = useState(false);

  const hours = heatmap?.hours || [];
  const currentFrame = hours[sliderHour] || hours[0];

  useEffect(() => {
    if (!playing || hours.length === 0) return;
    const timer = setInterval(() => {
      onSliderChange((prev) => (prev >= hours.length - 1 ? 0 : prev + 1));
    }, 600);
    return () => clearInterval(timer);
  }, [playing, hours.length, onSliderChange]);

  const activeRouteFrame = useMemo(() => {
    if (!currentFrame?.routes) return null;
    return (
      currentFrame.routes.find((r) => r.route_id === selectedRouteId) || currentFrame.routes[0]
    );
  }, [currentFrame, selectedRouteId]);

  const chartSeries = useMemo(() => {
    return hours.map((h) => {
      const rf = h.routes?.find((r) => r.route_id === selectedRouteId) || h.routes?.[0];
      const pts = (rf?.points || []).filter((p) => p.forecast_available);
      if (pts.length === 0) {
        return {
          hour: h.hour_offset,
          label: `+${h.hour_offset}h`,
          maxWind: null,
          maxRain: null,
          maxSnow: null,
          maxRiskScore: null,
        };
      }
      return {
        hour: h.hour_offset,
        label: `+${h.hour_offset}h`,
        maxWind: Math.max(...pts.map((p) => p.wind_mph || 0)),
        maxRain: Math.max(...pts.map((p) => p.rain_in_hr || 0)),
        maxSnow: Math.max(...pts.map((p) => p.snow_in_hr || 0)),
        maxRiskScore: Math.max(...pts.map((p) => p.risk_score || 1)),
      };
    });
  }, [hours, selectedRouteId]);

  if (!heatmap || hours.length === 0) return null;

  const frameAvailable = Boolean(currentFrame?.forecast_available);

  return (
    <section
      id="weather-telemetry"
      tabIndex={-1}
      className={`spotter-panel p-5 md:p-6 space-y-5 scroll-mt-24 transition-shadow duration-300 focus:outline-none ${
        highlighted ? "ring-2 ring-sky-400 shadow-[0_0_0_4px_rgba(56,189,248,0.2)]" : ""
      }`}
    >
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pb-4 border-b border-sky-100/80">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-sky-50 border border-sky-200/70 text-sky-600 shrink-0">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-[#071a36]">
              Trip Corridor Weather Heatmap &amp; 0–48 Hour Forecast Timeline
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Scrub future forecast hours to inspect wind, precipitation, and load-adjusted corridor risk (synced live with the map heatmap).
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 bg-gradient-to-r from-[#040d1d] to-[#0c315e] text-white px-4 py-2 rounded-xl text-xs font-bold shadow-sm shrink-0 tabular-nums border border-sky-300/20">
          <Clock className="w-4 h-4 text-sky-300" />
          <span>
            +{sliderHour} hr • {formatDateTime(currentFrame?.timestamp)}
          </span>
        </div>
      </div>

      {/* Forecast Timeline Scrubber */}
      <div className="bg-sky-50/75 backdrop-blur-md border border-sky-100 rounded-xl p-4 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center gap-4">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            className="px-4 py-2 rounded-xl bg-[#071a36] hover:bg-[#040d1d] text-white text-xs font-bold inline-flex items-center justify-center gap-1.5 shrink-0 shadow-sm transition"
          >
            {playing ? <Pause className="w-3.5 h-3.5 text-sky-300" /> : <Play className="w-3.5 h-3.5 text-sky-300" />}
            {playing ? "Pause" : "Play 48h"}
          </button>

          <div className="flex-1">
            <input
              type="range"
              min={heatmap.min_hour ?? 0}
              max={heatmap.max_hour ?? 48}
              step={1}
              value={sliderHour}
              onChange={(e) => {
                setPlaying(false);
                onSliderChange(Number(e.target.value));
              }}
              aria-label="Forecast hour slider (0 to 48 hours)"
              className="w-full spotter-slider"
            />
            <div className="flex justify-between text-[11px] font-semibold text-slate-500 mt-2 tabular-nums">
              <span>0h</span>
              <span className="hidden sm:inline">+6h</span>
              <span>+12h</span>
              <span className="hidden sm:inline">+18h</span>
              <span>+24h</span>
              <span className="hidden sm:inline">+30h</span>
              <span>+36h</span>
              <span className="hidden sm:inline">+42h</span>
              <span>+48h</span>
            </div>
          </div>
        </div>
      </div>

      {!frameAvailable && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex items-start gap-2.5 text-xs text-amber-900">
          <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">Forecast Data Unavailable for Selected Hour (+{sliderHour}h)</p>
            <p className="mt-0.5">
              The selected forecast timestamp ({formatDateTime(currentFrame?.timestamp)}) exceeds the available weather API forecast horizon.
            </p>
          </div>
        </div>
      )}

      {/* Corridor Checkpoint Snapshots */}
      {activeRouteFrame && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
              Corridor Checkpoint Snapshots — {activeRouteFrame.route_name} at +{sliderHour}h
            </h3>
            <span className="text-[11px] font-bold text-sky-900 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200/70 tabular-nums">
              {activeRouteFrame.points.length} corridor points
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 lg:grid-cols-6 gap-2.5">
            {activeRouteFrame.points.map((pt) => {
              const style = getRiskStyle(pt.load_adjusted_risk);
              return (
                <div
                  key={pt.checkpoint_index}
                  className="rounded-xl border border-white/85 ring-1 ring-sky-950/[0.06] p-3 bg-white/85 backdrop-blur-md shadow-sm hover:bg-white hover:shadow-md hover:-translate-y-0.5 transition-all flex flex-col justify-between"
                  style={{ borderTopWidth: "4px", borderTopColor: style.hex }}
                >
                  <div>
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-xs font-extrabold text-[#071a36] tabular-nums inline-flex items-center gap-1">
                        <WeatherConditionIcon
                          forecastAvailable={pt.forecast_available}
                          windMph={pt.wind_mph}
                          rainInHr={pt.rain_in_hr}
                          snowInHr={pt.snow_in_hr}
                          weatherCode={pt.weather_code}
                          className="w-3.5 h-3.5"
                        />
                        {pt.distance_miles} mi
                      </span>
                      <RiskBadge level={pt.load_adjusted_risk} />
                    </div>
                    <p className="text-[11px] text-slate-500 truncate mt-1" title={pt.label}>
                      {pt.label}
                    </p>
                  </div>

                  {pt.forecast_available ? (
                    <div className="mt-2.5 pt-2 border-t border-slate-100 text-[11px] text-slate-600 space-y-1 tabular-nums">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <Thermometer className="w-3 h-3 text-sky-600" /> Temp
                        </span>
                        <span className="font-bold text-[#071a36]">{formatTemperatureF(pt.temperature_f)}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <Wind className="w-3 h-3 text-sky-600" /> Wind
                        </span>
                        <span className="font-bold text-[#071a36]">{pt.wind_mph} mph</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <CloudRain className="w-3 h-3 text-sky-600" /> Rain
                        </span>
                        <span className="font-bold text-[#071a36]">{pt.rain_in_hr} in/h</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <CloudSnow className="w-3 h-3 text-sky-600" /> Snow
                        </span>
                        <span className="font-bold text-[#071a36]">{pt.snow_in_hr} in/h</span>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-2.5 pt-2 border-t border-slate-100 text-[11px] text-slate-500 space-y-1 tabular-nums">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1 text-slate-500">
                          <Thermometer className="w-3 h-3 text-slate-400" /> Temp
                        </span>
                        <span className="font-bold text-slate-500">N/A</span>
                      </div>
                      <p className="text-slate-400 italic">Forecast unavailable</p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 48-Hour Peak Weather & Risk Trend Chart */}
      <div className="pt-1">
        <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-2.5">
          48-Hour Peak Corridor Wind &amp; Risk Trend ({activeRouteFrame?.route_name || "Selected Route"})
        </h3>
        <div className="h-64 w-full bg-gradient-to-b from-sky-50/55 to-white/85 backdrop-blur-md border border-sky-100 rounded-xl p-3">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartSeries} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="windAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#0284c7" stopOpacity={0.22} />
                  <stop offset="95%" stopColor="#0284c7" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#475569" }} interval={5} />
              <YAxis
                yAxisId="wind"
                tick={{ fontSize: 11, fill: "#475569" }}
                label={{ value: "mph", angle: -90, position: "insideLeft", fontSize: 11, fill: "#475569" }}
              />
              <YAxis
                yAxisId="risk"
                orientation="right"
                domain={[0, 5]}
                ticks={[1, 2, 3, 4, 5]}
                tick={{ fontSize: 11, fill: "#475569" }}
              />
              <Tooltip
                contentStyle={{
                  fontSize: "12px",
                  borderRadius: "12px",
                  borderColor: "#bae6fd",
                  boxShadow: "0 10px 28px -6px rgba(7, 26, 54, 0.18)",
                }}
              />
              <ReferenceLine
                yAxisId="wind"
                x={`+${sliderHour}h`}
                stroke="#071a36"
                strokeWidth={2}
                strokeDasharray="4 4"
              />
              <Bar
                yAxisId="risk"
                dataKey="maxRiskScore"
                name="Max Risk Score (1-5)"
                fill="#bae6fd"
                radius={[4, 4, 0, 0]}
              />
              <Area
                yAxisId="wind"
                type="monotone"
                dataKey="maxWind"
                stroke="none"
                fill="url(#windAreaGrad)"
              />
              <Line
                yAxisId="wind"
                type="monotone"
                dataKey="maxWind"
                name="Peak Wind (mph)"
                stroke="#0284c7"
                strokeWidth={2.5}
                dot={false}
                activeDot={{ r: 5, fill: "#071a36", stroke: "#38bdf8", strokeWidth: 2 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </section>
  );
}
