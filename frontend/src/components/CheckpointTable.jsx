import React, { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, MapPin, ListChecks } from "lucide-react";
import RiskBadge from "./RiskBadge";
import WeatherConditionIcon from "./WeatherConditionIcon";
import { formatDateTime } from "../utils/riskUtils";

const RISK_FILTERS = ["All", "Low", "Moderate", "High", "Severe", "No Travel", "Unknown"];

export default function CheckpointTable({ route, onFocusCheckpoint }) {
  const [filterRisk, setFilterRisk] = useState("All");
  const [sortBy, setSortBy] = useState("index");
  const [sortAsc, setSortAsc] = useState(true);

  useEffect(() => {
    setFilterRisk("All");
  }, [route?.id]);

  const countsByRisk = useMemo(() => {
    const counts = {
      All: route?.checkpoints?.length || 0,
      Low: 0,
      Moderate: 0,
      High: 0,
      Severe: 0,
      "No Travel": 0,
      Unknown: 0,
    };
    (route?.checkpoints || []).forEach((cp) => {
      const level = cp.risk?.load_adjusted_risk || "Unknown";
      if (Object.prototype.hasOwnProperty.call(counts, level)) {
        counts[level] += 1;
      } else {
        counts.Unknown += 1;
      }
    });
    return counts;
  }, [route]);

  const rows = useMemo(() => {
    if (!route?.checkpoints) return [];
    let list = route.checkpoints;
    if (filterRisk !== "All") {
      list = list.filter((cp) => cp.risk?.load_adjusted_risk === filterRisk);
    }
    return [...list].sort((a, b) => {
      let va = 0;
      let vb = 0;
      if (sortBy === "index") {
        va = a.index;
        vb = b.index;
      } else if (sortBy === "wind") {
        va = a.weather?.wind_mph ?? -1;
        vb = b.weather?.wind_mph ?? -1;
      } else if (sortBy === "rain") {
        va = a.weather?.rain_in_hr ?? -1;
        vb = b.weather?.rain_in_hr ?? -1;
      } else if (sortBy === "snow") {
        va = a.weather?.snow_in_hr ?? -1;
        vb = b.weather?.snow_in_hr ?? -1;
      } else if (sortBy === "risk") {
        va = a.risk?.risk_score ?? 0;
        vb = b.risk?.risk_score ?? 0;
      }
      return sortAsc ? va - vb : vb - va;
    });
  }, [route, filterRisk, sortBy, sortAsc]);

  if (!route) return null;

  const toggleSort = (field) => {
    if (sortBy === field) {
      setSortAsc((prev) => !prev);
    } else {
      setSortBy(field);
      setSortAsc(field === "index");
    }
  };

  return (
    <section className="spotter-panel overflow-hidden">
      <div className="px-5 py-4 border-b border-sky-100/80 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-sky-50 border border-sky-200/70 text-sky-600 shrink-0">
            <ListChecks className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-[#071a36]">
              Detailed Checkpoint Breakdown — {route.name}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Arrival-time forecasts and load-adjusted risk classifications across {route.checkpoints.length} checkpoints.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {RISK_FILTERS.map((rf) => {
            const count = countsByRisk[rf] ?? 0;
            return (
              <button
                key={rf}
                type="button"
                onClick={() => setFilterRisk(rf)}
                className={`px-3 py-1 rounded-full text-xs font-bold border transition inline-flex items-center gap-1 ${
                  filterRisk === rf
                    ? "bg-[#071a36] text-white border-[#071a36] shadow-sm"
                    : count === 0 && rf !== "All"
                      ? "bg-white/60 text-slate-400 border-slate-200 hover:bg-sky-50"
                      : "bg-sky-50/85 text-sky-900 border-sky-200/70 hover:bg-sky-100"
                }`}
              >
                <span>{rf}</span>
                <span className="opacity-75 tabular-nums">({count})</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="overflow-x-auto custom-scrollbar">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-sky-50/75 border-b border-sky-100 text-[#0c315e] uppercase tracking-wider text-[11px]">
              <th className="py-3 px-4 font-bold">
                <button type="button" onClick={() => toggleSort("index")} className="inline-flex items-center gap-1 hover:text-sky-700">
                  Mile / Location <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-3 font-bold">Est. Arrival</th>
              <th className="py-3 px-3 font-bold">Cond.</th>
              <th className="py-3 px-3 font-bold">
                <button type="button" onClick={() => toggleSort("wind")} className="inline-flex items-center gap-1 hover:text-sky-700">
                  Wind (mph) <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-3 font-bold">
                <button type="button" onClick={() => toggleSort("rain")} className="inline-flex items-center gap-1 hover:text-sky-700">
                  Rain (in/hr) <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-3 font-bold">
                <button type="button" onClick={() => toggleSort("snow")} className="inline-flex items-center gap-1 hover:text-sky-700">
                  Snow (in/hr) <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-3 font-bold">Weather Risk</th>
              <th className="py-3 px-3 font-bold">
                <button type="button" onClick={() => toggleSort("risk")} className="inline-flex items-center gap-1 hover:text-sky-700">
                  Final Risk <ArrowUpDown className="w-3 h-3" />
                </button>
              </th>
              <th className="py-3 px-4 font-bold">Reason &amp; Load Rule Impact</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={9} className="py-8 text-center text-slate-500">
                  No checkpoints classified as <strong>{filterRisk}</strong> along {route.name}.
                </td>
              </tr>
            ) : (
              rows.map((cp) => {
                const wx = cp.weather || {};
                const risk = cp.risk || {};
                return (
                  <tr key={cp.index} className="hover:bg-sky-50/45 transition-colors">
                    <td className="py-3 px-4">
                      <button
                        type="button"
                        onClick={() => onFocusCheckpoint && onFocusCheckpoint(cp)}
                        className="text-left group"
                      >
                        <div className="font-bold text-[#071a36] group-hover:text-sky-600 inline-flex items-center gap-1 tabular-nums transition-colors">
                          <MapPin className="w-3.5 h-3.5 text-sky-500 group-hover:text-sky-600" />
                          {cp.distance_from_origin_miles} mi
                        </div>
                        <div className="text-[11px] text-slate-500">{cp.label}</div>
                      </button>
                    </td>
                    <td className="py-3 px-3 whitespace-nowrap text-slate-700 tabular-nums">
                      <div>{formatDateTime(cp.estimated_arrival_time)}</div>
                      {wx.forecast_timestamp && (
                        <div className="text-[10px] text-slate-400">
                          Slot: {formatDateTime(wx.forecast_timestamp)}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-3">
                      <WeatherConditionIcon
                        forecastAvailable={wx.forecast_available}
                        windMph={wx.wind_mph}
                        rainInHr={wx.rain_in_hr}
                        snowInHr={wx.snow_in_hr}
                        weatherCode={wx.weather_code}
                        className="w-4 h-4"
                      />
                    </td>
                    <td className="py-3 px-3 font-bold text-[#071a36] tabular-nums">
                      {wx.forecast_available ? `${wx.wind_mph}` : "—"}
                    </td>
                    <td className="py-3 px-3 font-bold text-[#071a36] tabular-nums">
                      {wx.forecast_available ? `${wx.rain_in_hr}` : "—"}
                    </td>
                    <td className="py-3 px-3 font-bold text-[#071a36] tabular-nums">
                      {wx.forecast_available ? `${wx.snow_in_hr}` : "—"}
                    </td>
                    <td className="py-3 px-3">
                      <RiskBadge level={risk.weather_risk} />
                    </td>
                    <td className="py-3 px-3">
                      <div className="flex flex-col items-start gap-1">
                        <RiskBadge level={risk.load_adjusted_risk} />
                        {risk.load_rule_applied && (
                          <span className="text-[10px] font-bold text-red-700 bg-red-50 px-1.5 py-0.5 rounded border border-red-200">
                            Load Rule Applied
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-slate-600 max-w-xs leading-relaxed">
                      {risk.reason}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
