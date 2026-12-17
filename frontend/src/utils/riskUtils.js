export const RISK_CONFIG = {
  Low: {
    hex: "#16a34a",
    bgClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    dotClass: "bg-emerald-600",
    heatWeight: 0.2,
  },
  Moderate: {
    hex: "#eab308",
    bgClass: "bg-yellow-50 text-yellow-800 border-yellow-300",
    dotClass: "bg-yellow-500",
    heatWeight: 0.45,
  },
  High: {
    hex: "#f97316",
    bgClass: "bg-orange-50 text-orange-800 border-orange-300",
    dotClass: "bg-orange-500",
    heatWeight: 0.7,
  },
  Severe: {
    hex: "#ef4444",
    bgClass: "bg-red-50 text-red-800 border-red-300",
    dotClass: "bg-red-500",
    heatWeight: 0.9,
  },
  "No Travel": {
    hex: "#7f1d1d",
    bgClass: "bg-red-950 text-red-50 border-red-900",
    dotClass: "bg-red-900",
    heatWeight: 1.0,
  },
  Unknown: {
    hex: "#64748b",
    bgClass: "bg-slate-100 text-slate-700 border-slate-300",
    dotClass: "bg-slate-500",
    heatWeight: 0.1,
  },
};

export function getRiskStyle(riskLevel) {
  return RISK_CONFIG[riskLevel] || RISK_CONFIG.Unknown;
}

export function formatDuration(minutes) {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) return "—";
  const total = Math.round(minutes);
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  if (hrs === 0) return `${mins} min`;
  return `${hrs} hr ${mins} min`;
}

export function formatDateTime(isoString) {
  if (!isoString) return "Unavailable";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return isoString;
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const ROUTE_LINE_COLORS = ["#2563eb", "#7c3aed", "#0d9488"];
