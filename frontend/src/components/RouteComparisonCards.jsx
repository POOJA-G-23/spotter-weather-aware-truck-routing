import React from "react";
import { CheckCircle2, AlertOctagon, Clock, Navigation2, MapPin, Award } from "lucide-react";
import RiskBadge from "./RiskBadge";
import { ROUTE_LINE_COLORS, formatDateTime, formatDuration } from "../utils/riskUtils";

export default function RouteComparisonCards({ routes, selectedRouteId, onSelectRoute }) {
  if (!routes || routes.length === 0) return null;

  return (
    <section className="space-y-3.5">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2 px-1">
        <div>
          <h2 className="font-display text-base font-bold text-[#071a36]">
            Alternative Route Comparison
          </h2>
          <p className="text-xs text-slate-600 mt-0.5">
            Ranked strictly by No-Travel gate → Severe miles → High-risk miles → Average risk → Travel time. Select any card to focus on the map.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {routes.map((route, idx) => {
          const isSelected = route.id === selectedRouteId;
          const isRec = route.is_recommended;
          const m = route.metrics;
          const lineColor = ROUTE_LINE_COLORS[idx % ROUTE_LINE_COLORS.length];

          return (
            <button
              key={route.id}
              type="button"
              onClick={() => onSelectRoute(route.id)}
              className={`text-left rounded-2xl border overflow-hidden transition-all duration-200 relative flex flex-col justify-between bg-white/90 backdrop-blur-xl hover:-translate-y-0.5 ${
                isSelected
                  ? "border-sky-500 ring-4 ring-sky-200/75 shadow-[0_18px_40px_-10px_rgba(2,132,199,0.28)]"
                  : "border-white/85 ring-1 ring-sky-950/[0.07] hover:border-sky-300 shadow-[0_14px_36px_-12px_rgba(7,26,54,0.16)]"
              }`}
            >
              {/* Colored corridor accent rail */}
              <div className="h-1.5 w-full" style={{ backgroundColor: lineColor }} />

              <div className="p-5 flex-1 flex flex-col justify-between w-full">
                <div>
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <span
                        className="w-3 h-3 rounded-full shrink-0 mt-1 ring-2 ring-white shadow-sm"
                        style={{ backgroundColor: lineColor }}
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="font-display text-sm font-extrabold text-[#071a36]">
                            {route.name}
                          </h3>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-50 text-sky-900 border border-sky-200/80">
                            Rank #{route.rank}
                          </span>
                        </div>
                        <p className="text-xs text-slate-500 line-clamp-1 mt-0.5" title={route.summary}>
                          {route.summary}
                        </p>
                      </div>
                    </div>
                    <RiskBadge level={m.overall_risk} />
                  </div>

                  <div className="flex flex-wrap gap-1.5 mb-3">
                    {isRec && !m.has_no_travel && (
                      <div className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-800 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
                        <Award className="w-3.5 h-3.5 text-emerald-600" />
                        Recommended Safest Route
                      </div>
                    )}

                    {m.has_no_travel && (
                      <div className="inline-flex items-center gap-1 text-[11px] font-bold text-red-50 bg-red-900 border border-red-950 px-2.5 py-0.5 rounded-full">
                        <AlertOctagon className="w-3.5 h-3.5" />
                        {m.no_travel_checkpoints} No-Travel Checkpoint(s)
                      </div>
                    )}

                    {!isRec && !m.has_no_travel && (
                      <div className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600 bg-slate-100/90 border border-slate-200 px-2.5 py-0.5 rounded-full">
                        <CheckCircle2 className="w-3 h-3 text-slate-500" />
                        Operable Alternative
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs pt-3 border-t border-slate-100 tabular-nums">
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        Distance
                      </span>
                      <span className="font-extrabold text-[#071a36]">{m.total_distance_miles} mi</span>
                    </div>
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        ETA Duration
                      </span>
                      <span className="font-extrabold text-[#071a36] inline-flex items-center gap-1">
                        <Clock className="w-3 h-3 text-sky-600" />
                        {formatDuration(m.duration_minutes)}
                      </span>
                    </div>
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        Severe Miles
                      </span>
                      <span className={`font-extrabold ${m.severe_risk_miles > 0 ? "text-red-600" : "text-slate-800"}`}>
                        {m.severe_risk_miles} mi
                      </span>
                    </div>
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        High-Risk Miles
                      </span>
                      <span className={`font-extrabold ${m.high_risk_miles > 0 ? "text-orange-600" : "text-slate-800"}`}>
                        {m.high_risk_miles} mi
                      </span>
                    </div>
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        Average Risk
                      </span>
                      <span className="font-extrabold text-slate-800">
                        {m.average_risk_score !== null ? `${m.average_risk_score.toFixed(2)} / 5` : "N/A"}
                      </span>
                    </div>
                    <div className="rounded-lg bg-sky-50/45 px-2.5 py-2 border border-sky-100/80">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold tracking-wider">
                        Checkpoints
                      </span>
                      <span className="font-extrabold text-slate-800 inline-flex items-center gap-1">
                        <MapPin className="w-3 h-3 text-sky-600" />
                        {m.checkpoint_count}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-3.5 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] gap-2">
                  <span className="font-bold text-[#0c315e] truncate">{m.safety_status}</span>
                  <span className="text-slate-400 inline-flex items-center gap-1 shrink-0 tabular-nums">
                    <Navigation2 className="w-3 h-3 text-sky-500" />
                    {formatDateTime(route.estimated_arrival_time)}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
