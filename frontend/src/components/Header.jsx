import React, { useState } from "react";
import { Truck, ShieldCheck, BookOpen, X, Radio } from "lucide-react";

export default function Header({ onTelemetryClick }) {
  const [showRulesModal, setShowRulesModal] = useState(false);

  const handleTelemetryClick = () => {
    if (typeof onTelemetryClick === "function") {
      onTelemetryClick();
      return;
    }
    const target = document.getElementById("weather-telemetry");
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
      if (typeof target.focus === "function") {
        target.focus({ preventScroll: true });
      }
    }
  };

  return (
    <>
      <header className="bg-[#040d1d]/80 backdrop-blur-xl text-white border-b border-sky-300/15 sticky top-0 z-40 shadow-[0_8px_28px_-8px_rgba(3,11,26,0.45)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-16 py-2 flex flex-wrap items-center justify-between gap-2 sm:gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-sky-400 via-sky-500 to-blue-700 flex items-center justify-center shadow-lg shadow-sky-950/60 ring-1 ring-white/25">
              <Truck className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-extrabold tracking-[0.2em] uppercase text-sky-300">
                  Spotter
                </span>
                <span className="text-white/25">/</span>
                <h1 className="font-display text-sm sm:text-base font-bold tracking-tight text-white">
                  Weather Intelligence &amp; Truck Routing
                </h1>
              </div>
              <p className="text-[11px] text-sky-100/75 hidden sm:block">
                Enterprise corridor forecasting, cargo-load hazard modeling &amp; HGV dispatch safety
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
            <button
              type="button"
              onClick={handleTelemetryClick}
              aria-label="Go to Live Weather and HGV Telemetry"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-500/15 hover:bg-emerald-500/25 active:scale-[0.98] border border-emerald-400/25 hover:border-emerald-300/45 text-emerald-200 text-[11px] font-semibold transition cursor-pointer focus:outline-none focus:ring-2 focus:ring-emerald-300/60"
            >
              <Radio className="w-3 h-3 text-emerald-300 animate-pulse shrink-0" />
              Live Weather &amp; HGV Telemetry
            </button>
            <button
              type="button"
              onClick={() => setShowRulesModal(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-semibold border border-sky-200/20 transition"
            >
              <BookOpen className="w-3.5 h-3.5 text-sky-300" />
              Risk &amp; Load Rules
            </button>
            <span className="hidden md:inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-500/15 border border-sky-400/25 text-sky-200 text-xs font-semibold">
              <ShieldCheck className="w-3.5 h-3.5 text-sky-300" />
              Dispatch Safety
            </span>
          </div>
        </div>
      </header>

      {showRulesModal && (
        <div className="fixed inset-0 z-50 bg-[#040d1d]/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white/95 backdrop-blur-xl rounded-2xl max-w-2xl w-full shadow-2xl border border-sky-100 overflow-hidden">
            <div className="px-6 py-4 bg-gradient-to-r from-[#040d1d] via-[#071a36] to-[#0c315e] text-white flex items-center justify-between">
              <div>
                <h2 className="font-display text-base font-bold">
                  Weather Classification Thresholds &amp; Load-Weight Rules
                </h2>
                <p className="text-[11px] text-sky-200/80 mt-0.5">
                  Assessment risk thresholds, non-overlapping boundaries, and cargo overrides
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowRulesModal(false)}
                className="p-1.5 rounded-lg hover:bg-white/10 text-sky-200 transition"
                aria-label="Close modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4 text-xs text-slate-700 max-h-[75vh] overflow-y-auto custom-scrollbar">
              <div className="rounded-xl bg-sky-50/80 border border-sky-100 p-3.5">
                <h3 className="font-bold text-slate-900 mb-1">
                  Non-Overlapping Boundary Convention
                </h3>
                <p className="text-slate-600 leading-relaxed">
                  Half-open lower-inclusive intervals <code>[low, high)</code> eliminate gaps and overlaps for decimal readings
                  (e.g., <code>0.25 in/hr</code> rain → High; <code>1.0 in/hr</code> snow → High). Severe upper bounds for rain (<code>1.00</code>) and snow (<code>3.0</code>) are inclusive because No Travel is strictly greater than those limits.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="border border-slate-200 rounded-xl p-3.5 bg-slate-50/80">
                  <p className="font-bold text-slate-900 mb-2">Wind Speed (mph)</p>
                  <ul className="space-y-1 text-slate-700">
                    <li><strong>Low:</strong> &lt; 25</li>
                    <li><strong>Moderate:</strong> 25 to &lt; 35</li>
                    <li><strong>High:</strong> 35 to &lt; 45</li>
                    <li><strong>Severe:</strong> 45 to &lt; 55</li>
                    <li><strong>No Travel:</strong> &ge; 55</li>
                  </ul>
                </div>
                <div className="border border-slate-200 rounded-xl p-3.5 bg-slate-50/80">
                  <p className="font-bold text-slate-900 mb-2">Rainfall (in/hr)</p>
                  <ul className="space-y-1 text-slate-700">
                    <li><strong>Low:</strong> &lt; 0.10</li>
                    <li><strong>Moderate:</strong> 0.10 to &lt; 0.25</li>
                    <li><strong>High:</strong> 0.25 to &lt; 0.50</li>
                    <li><strong>Severe:</strong> 0.50 to &le; 1.00</li>
                    <li><strong>No Travel:</strong> &gt; 1.00</li>
                  </ul>
                </div>
                <div className="border border-slate-200 rounded-xl p-3.5 bg-slate-50/80">
                  <p className="font-bold text-slate-900 mb-2">Snowfall (in/hr)</p>
                  <ul className="space-y-1 text-slate-700">
                    <li><strong>Low:</strong> &lt; 0.5</li>
                    <li><strong>Moderate:</strong> 0.5 to &lt; 1.0</li>
                    <li><strong>High:</strong> 1.0 to &lt; 2.0</li>
                    <li><strong>Severe:</strong> 2.0 to &le; 3.0</li>
                    <li><strong>No Travel:</strong> &gt; 3.0</li>
                  </ul>
                </div>
              </div>

              <div className="border border-red-200 bg-red-50 rounded-xl p-3.5 text-red-900">
                <p className="font-bold mb-1">Load-Based Risk Escalation Rules</p>
                <ul className="list-disc pl-4 space-y-1">
                  <li>Wind &ge; 55 mph → <strong>No Travel</strong> for any load weight.</li>
                  <li>Wind 45–54 mph AND load &gt; 30,000 lb → <strong>No Travel</strong>.</li>
                  <li>Wind 35–44 mph AND load &gt; 40,000 lb → <strong>Severe</strong>.</li>
                </ul>
              </div>

              <div className="border border-sky-200 bg-sky-50 rounded-xl p-3.5 text-slate-900">
                <p className="font-bold mb-1 text-sky-950">Lexicographic Route Recommendation Priority</p>
                <ol className="list-decimal pl-4 space-y-0.5 text-slate-700">
                  <li>Exclude routes containing any <strong>No Travel</strong> checkpoint when a safer route exists.</li>
                  <li>Fewest <strong>Severe-risk</strong> miles.</li>
                  <li>Fewest <strong>High-risk</strong> miles.</li>
                  <li>Lowest average checkpoint risk score.</li>
                  <li>Shortest travel time.</li>
                </ol>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
