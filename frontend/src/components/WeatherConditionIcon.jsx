import React from "react";
import {
  Sun,
  CloudSun,
  Cloud,
  CloudRain,
  CloudSnow,
  Wind,
  CloudLightning,
  HelpCircle,
} from "lucide-react";

/**
 * Selects a clean weather icon from real checkpoint forecast values.
 */
export default function WeatherConditionIcon({
  forecastAvailable,
  windMph = 0,
  rainInHr = 0,
  snowInHr = 0,
  weatherCode = null,
  className = "w-4 h-4",
}) {
  if (!forecastAvailable) {
    return <HelpCircle className={`${className} text-slate-400`} title="Forecast unavailable" />;
  }

  const codeStr = weatherCode !== null && weatherCode !== undefined ? String(weatherCode).toLowerCase() : "";

  if (snowInHr > 0 || codeStr.includes("snow")) {
    return <CloudSnow className={`${className} text-sky-500`} />;
  }
  if (codeStr.includes("thunder") || Number(weatherCode) >= 95) {
    return <CloudLightning className={`${className} text-amber-500`} />;
  }
  if (rainInHr > 0 || codeStr.includes("rain") || codeStr.includes("drizzle") || (Number(weatherCode) >= 51 && Number(weatherCode) <= 82)) {
    return <CloudRain className={`${className} text-blue-600`} />;
  }
  if (windMph >= 25) {
    return <Wind className={`${className} text-amber-600`} />;
  }
  if (codeStr.includes("cloud") || codeStr.includes("fog") || Number(weatherCode) >= 3) {
    return <Cloud className={`${className} text-slate-500`} />;
  }
  if (codeStr.includes("partly") || codeStr.includes("fair") || Number(weatherCode) === 1 || Number(weatherCode) === 2) {
    return <CloudSun className={`${className} text-sky-500`} />;
  }
  return <Sun className={`${className} text-amber-500`} />;
}
