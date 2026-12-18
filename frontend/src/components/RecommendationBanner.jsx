import React from "react";
import { ShieldCheck, ShieldAlert, AlertTriangle, Info, Clock, Route } from "lucide-react";
import RiskBadge from "./RiskBadge";
import { formatDuration } from "../utils/riskUtils";

export default function RecommendationBanner({ recommendation, routes, routingMeta }) {
  if (!recommendation) return null;

  const recommended = routes.find((r) => r.id === recommendation.recommended_route_id) || routes[0];
  const metrics = recommended?.metrics;
  const allUnsafe = recommendation.all_routes_unsafe;
  const hasNoTravel = metrics?.has_no_travel;

  const bannerTheme =
    allUnsafe || hasNoTravel
      ? "bg-gradient-to-br from-red-50/90 via-white/90 to-red-50/60 border-red-200/90 text-red-950"
      : recommendation.recommended_route_safe
        ? "bg-gradient-to-br from-white/90 via-sky-50/75 to-emerald-50/45 border-white/85 text-slate-900"
        : "bg-gradient-to-br from-amber-50/90 via-white/90 to-amber-50/55 border-amber-200/90 text-amber-950";

  const Icon =
    allUnsafe || hasNoTravel
      ? ShieldAlert
      : recommendation.recommended_route_safe
        ? ShieldCheck
        : AlertTriangle;

  const iconWrap =
    allUnsafe || hasNoTravel
      ? "bg-red-100 text-red-700 border-red-200"
      : recommendation.recommended_route_safe
        ? "bg-sky-100 text-sky-700 border-sky-200"
        : "bg-amber-100 text-amber-700 border-amber-200";

  const visibleWarnings = (routingMeta?.warnings || []).filter(
    (w) =>
      typeof w === "string" &&
      !w.includes("ORS_API_KEY") &&
      !w.includes("OpenRouteService API key")
  );

  return (
    <section className="space-y-3">
      {allUnsafe && (
        <div className="p-4 rounded-2xl bg-gradient-to-r from-red-950 via-red-900 to-red-800 text-white border border-red-950 shadow-card flex items-start gap-3">
          <ShieldAlert className="w-6 h-6 text-red-200 shrink-0 mt-0.5" />
          <div>
            <h3 className="font-display text-sm font-bold uppercase tracking-wide">
              Critical Dispatch Warning: No Safe Route Available
            </h3>
            <p className="text-xs text-red-100 mt-1 leading-relaxed">
              Every evaluated route contains at least one <strong>No Travel</strong> checkpoint under the current
              weather and truck load rules. Do not dispatch until weather conditions clear or cargo weight is adjusted.
            </p>
          </div>
        </div>
      )}

      <div
        className={`backdrop-blur-xl rounded-2xl border ring-1 ring-sky-950/[0.07] p-5 md:p-6 shadow-[0_14px_38px_-12px_rgba(7,26,54,0.16),0_2px_8px_-2px_rgba(14,165,233,0.08)] ${bannerTheme}`}
      >
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="flex items-start gap-4">
            <div className={`p-3 rounded-2xl border shadow-sm shrink-0 ${iconWrap}`}>
              <Icon className="w-6 h-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[10px] font-extrabold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-[#071a36] text-white">
                  {allUnsafe ? "Least-Severe Option (Unsafe)" : "Recommended Dispatch Route"}
                </span>
                {metrics && <RiskBadge level={metrics.overall_risk} size="sm" />}
                <span className="text-xs font-semibold text-slate-600">
                  {recommendation.safety_status}
                </span>
              </div>
              <h2 className="font-display text-lg sm:text-xl font-extrabold mt-1.5 text-[#071a36]">
                {recommendation.headline}
              </h2>
              <p className="text-xs text-slate-600 mt-1 max-w-3xl leading-relaxed">
                {recommendation.explanation}
              </p>
            </div>
          </div>

          {metrics && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-white/85 backdrop-blur-md rounded-xl p-3.5 border border-sky-100/90 shadow-sm shrink-0 tabular-nums">
              <div className="px-1.5">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1">
                  <Route className="w-3 h-3 text-sky-600" /> Distance
                </p>
                <p className="text-sm font-extrabold text-[#071a36] mt-0.5">
                  {metrics.total_distance_miles} mi
                </p>
              </div>
              <div className="px-1.5">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1">
                  <Clock className="w-3 h-3 text-sky-600" /> Duration
                </p>
                <p className="text-sm font-extrabold text-[#071a36] mt-0.5">
                  {formatDuration(metrics.duration_minutes)}
                </p>
              </div>
              <div className="px-1.5">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Severe / High
                </p>
                <p className="text-sm font-extrabold text-[#071a36] mt-0.5">
                  {metrics.severe_risk_miles} / {metrics.high_risk_miles} mi
                </p>
              </div>
              <div className="px-1.5">
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Avg Risk
                </p>
                <p className="text-sm font-extrabold text-[#071a36] mt-0.5">
                  {metrics.average_risk_score !== null ? `${metrics.average_risk_score.toFixed(2)} / 5` : "N/A"}
                </p>
              </div>
            </div>
          )}
        </div>

        {visibleWarnings.length > 0 && (
          <div className="mt-4 pt-3 border-t border-sky-200/70 flex items-start gap-2 text-xs text-slate-600">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-sky-600" />
            <div className="space-y-0.5">
              {visibleWarnings.map((w, idx) => (
                <p key={idx}>{w}</p>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
