import React from "react";
import { getRiskStyle } from "../utils/riskUtils";

export default function RiskBadge({ level, size = "sm", className = "" }) {
  const style = getRiskStyle(level);
  const sizeClass =
    size === "lg" ? "px-3 py-1 text-xs font-bold" : "px-2.5 py-0.5 text-xs font-semibold";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border ${style.bgClass} ${sizeClass} ${className}`}
    >
      <span className={`h-2 w-2 rounded-full ${style.dotClass}`} />
      {level}
    </span>
  );
}
