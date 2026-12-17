import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet.heat";
import { Layers, Flame, Eye, Map, Compass } from "lucide-react";
import { ROUTE_LINE_COLORS, formatDateTime, getRiskStyle } from "../utils/riskUtils";

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildCheckpointPopupHtml(route, cp) {
  const wx = cp.weather || {};
  const risk = cp.risk || {};
  const riskStyle = getRiskStyle(risk.load_adjusted_risk);

  const windDisplay = wx.forecast_available ? `${wx.wind_mph} mph` : "Unavailable";
  const rainDisplay = wx.forecast_available ? `${wx.rain_in_hr} in/hr` : "Unavailable";
  const snowDisplay = wx.forecast_available ? `${wx.snow_in_hr} in/hr` : "Unavailable";

  return `
    <div style="min-width:255px;max-width:300px;font-family:Inter,system-ui,sans-serif;font-size:12px;line-height:1.45;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <strong style="font-size:13px;color:#071a36;">${escapeHtml(cp.label)}</strong>
        <span style="background:${riskStyle.hex};color:#fff;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;">
          ${escapeHtml(risk.load_adjusted_risk)}
        </span>
      </div>
      <div style="color:#475569;font-size:11px;margin-bottom:8px;">
        <strong>${escapeHtml(route.name)}</strong> • ${cp.distance_from_origin_miles} mi from origin<br/>
        <strong>Coords:</strong> ${cp.lat.toFixed(4)}, ${cp.lon.toFixed(4)}<br/>
        <strong>ETA:</strong> ${escapeHtml(formatDateTime(cp.estimated_arrival_time))}
      </div>
      <div style="background:#f0f7ff;border:1px solid #bae6fd;border-radius:8px;padding:7px 9px;margin-bottom:8px;">
        <div><strong>Wind Speed:</strong> ${escapeHtml(windDisplay)}</div>
        <div><strong>Rainfall:</strong> ${escapeHtml(rainDisplay)}</div>
        <div><strong>Snowfall:</strong> ${escapeHtml(snowDisplay)}</div>
        <div><strong>Weather Risk:</strong> ${escapeHtml(risk.weather_risk)}</div>
        <div><strong>Load-Adjusted Risk:</strong> ${escapeHtml(risk.load_adjusted_risk)}</div>
      </div>
      <div style="color:#334155;font-size:11px;">
        <strong>Classification Reason:</strong><br/>
        ${escapeHtml(risk.reason)}
      </div>
    </div>
  `;
}

export default function RouteMap({
  routes,
  origin,
  destination,
  selectedRouteId,
  onSelectRoute,
  heatmapFrame,
  focusedCheckpoint,
}) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const routeLayersRef = useRef(null);
  const checkpointLayersRef = useRef(null);
  const heatLayerRef = useRef(null);
  const endpointLayersRef = useRef(null);
  const [showHeatmapOverlay, setShowHeatmapOverlay] = useState(true);
  const [showAllRouteCheckpoints, setShowAllRouteCheckpoints] = useState(true);

  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [39.8283, -98.5795],
      zoom: 4,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map);

    routeLayersRef.current = L.layerGroup().addTo(map);
    checkpointLayersRef.current = L.layerGroup().addTo(map);
    endpointLayersRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !routeLayersRef.current || !checkpointLayersRef.current || !endpointLayersRef.current) return;

    routeLayersRef.current.clearLayers();
    checkpointLayersRef.current.clearLayers();
    endpointLayersRef.current.clearLayers();

    if (!routes || routes.length === 0) return;

    const orderedRoutes = [...routes].sort((a, b) =>
      a.id === selectedRouteId ? 1 : b.id === selectedRouteId ? -1 : 0
    );

    orderedRoutes.forEach((route) => {
      const originalIndex = routes.findIndex((r) => r.id === route.id);
      const isSelected = route.id === selectedRouteId;
      const color = ROUTE_LINE_COLORS[originalIndex % ROUTE_LINE_COLORS.length];

      const polyline = L.polyline(route.geometry, {
        color,
        weight: isSelected ? 6.5 : 3.5,
        opacity: isSelected ? 0.95 : 0.45,
        dashArray: isSelected ? null : originalIndex === 1 ? "8, 6" : "4, 6",
      });

      polyline.on("click", () => {
        if (onSelectRoute) onSelectRoute(route.id);
      });
      polyline.bindTooltip(`${route.name} (${route.metrics.total_distance_miles} mi)`, {
        sticky: true,
      });
      polyline.addTo(routeLayersRef.current);

      if (showAllRouteCheckpoints || isSelected) {
        (route.checkpoints || []).forEach((cp) => {
          const style = getRiskStyle(cp.risk?.load_adjusted_risk);
          const marker = L.circleMarker([cp.lat, cp.lon], {
            radius: isSelected ? 8 : 5,
            color: "#ffffff",
            weight: isSelected ? 2.5 : 1.5,
            fillColor: style.hex,
            fillOpacity: isSelected ? 0.96 : 0.65,
          });
          marker.bindPopup(buildCheckpointPopupHtml(route, cp), { maxWidth: 320 });
          marker.addTo(checkpointLayersRef.current);
        });
      }
    });

    if (origin) {
      L.circleMarker([origin.lat, origin.lon], {
        radius: 9.5,
        color: "#040d1d",
        weight: 3,
        fillColor: "#22c55e",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Origin:</strong> ${escapeHtml(origin.display_name || origin.short_name)}`)
        .addTo(endpointLayersRef.current);
    }

    if (destination) {
      L.circleMarker([destination.lat, destination.lon], {
        radius: 9.5,
        color: "#040d1d",
        weight: 3,
        fillColor: "#ef4444",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>Destination:</strong> ${escapeHtml(destination.display_name || destination.short_name)}`
        )
        .addTo(endpointLayersRef.current);
    }

    const activeRoute = routes.find((r) => r.id === selectedRouteId) || routes[0];
    if (activeRoute?.geometry?.length) {
      const bounds = L.latLngBounds(activeRoute.geometry);
      map.fitBounds(bounds, { padding: [44, 44] });
    }
  }, [routes, origin, destination, selectedRouteId, showAllRouteCheckpoints, onSelectRoute]);

  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;

    if (heatLayerRef.current) {
      map.removeLayer(heatLayerRef.current);
      heatLayerRef.current = null;
    }

    if (!showHeatmapOverlay || !heatmapFrame || !heatmapFrame.routes) return;

    const heatPoints = [];
    heatmapFrame.routes.forEach((r) => {
      (r.points || []).forEach((pt) => {
        if (pt.forecast_available) {
          const riskStyle = getRiskStyle(pt.load_adjusted_risk);
          heatPoints.push([pt.lat, pt.lon, riskStyle.heatWeight]);
        }
      });
    });

    if (heatPoints.length > 0 && typeof L.heatLayer === "function") {
      heatLayerRef.current = L.heatLayer(heatPoints, {
        radius: 26,
        blur: 20,
        maxZoom: 11,
        max: 1.0,
        gradient: {
          0.2: "#22c55e",
          0.45: "#eab308",
          0.7: "#f97316",
          0.9: "#ef4444",
          1.0: "#7f1d1d",
        },
      }).addTo(map);
    }
  }, [heatmapFrame, showHeatmapOverlay]);

  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !focusedCheckpoint) return;
    map.setView([focusedCheckpoint.lat, focusedCheckpoint.lon], Math.max(map.getZoom(), 9), {
      animate: true,
    });
  }, [focusedCheckpoint]);

  return (
    <section className="spotter-panel overflow-hidden ring-1 ring-sky-950/10 shadow-[0_18px_46px_-14px_rgba(7,26,54,0.22)]">
      {/* Dark-Navy Glass Geospatial Command Header */}
      <div className="px-5 py-4 bg-gradient-to-r from-[#040d1d]/95 via-[#071a36]/95 to-[#0c315e]/95 backdrop-blur-xl text-white flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-sky-300/15">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-sky-400/15 border border-sky-300/25 text-sky-300 shrink-0">
            <Map className="w-5 h-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-base font-bold text-white">
                Interactive Route &amp; Risk Corridor Map
              </h2>
              <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-sky-400/20 text-sky-200 border border-sky-300/25">
                <Compass className="w-3 h-3" />
                {routes.length} Active Corridor{routes.length === 1 ? "" : "s"}
              </span>
            </div>
            <p className="text-xs text-sky-100/75 mt-0.5">
              Click any checkpoint marker for ETA weather telemetry &amp; load-adjusted risk explanation.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowHeatmapOverlay((v) => !v)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition inline-flex items-center gap-1.5 ${
              showHeatmapOverlay
                ? "bg-sky-500/25 text-white border-sky-300/50 shadow-sm"
                : "bg-white/10 text-sky-200/80 border-white/15 hover:bg-white/15"
            }`}
          >
            <Flame className="w-3.5 h-3.5 text-sky-300" />
            {showHeatmapOverlay ? "Heatmap Overlay: ON" : "Heatmap Overlay: OFF"}
          </button>

          <button
            type="button"
            onClick={() => setShowAllRouteCheckpoints((v) => !v)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition inline-flex items-center gap-1.5 ${
              showAllRouteCheckpoints
                ? "bg-white text-[#071a36] border-white shadow-sm"
                : "bg-white/10 text-sky-200/80 border-white/15 hover:bg-white/15"
            }`}
          >
            {showAllRouteCheckpoints ? <Layers className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            {showAllRouteCheckpoints ? "All Route Checkpoints" : "Selected Route Only"}
          </button>
        </div>
      </div>

      {/* Prominent Map Viewport */}
      <div className="relative">
        <div ref={mapContainerRef} className="w-full h-[520px] md:h-[620px] z-0" />

        {/* Unified Frosted Legend & Route Switcher Footer */}
        <div className="bg-white/90 backdrop-blur-xl border-t border-sky-100 px-5 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-3.5">
            <span className="font-bold text-[#071a36] uppercase tracking-wider text-[11px]">
              Risk Scale:
            </span>
            {[
              ["Low", "#16a34a"],
              ["Moderate", "#eab308"],
              ["High", "#f97316"],
              ["Severe", "#ef4444"],
              ["No Travel", "#7f1d1d"],
              ["Unknown", "#64748b"],
            ].map(([label, hex]) => (
              <span key={label} className="inline-flex items-center gap-1.5 text-slate-700 font-semibold">
                <span
                  className="w-3 h-3 rounded-full inline-block ring-1 ring-black/15"
                  style={{ backgroundColor: hex }}
                />
                {label}
              </span>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {routes.map((r, i) => (
              <button
                key={r.id}
                type="button"
                onClick={() => onSelectRoute(r.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl border text-[11px] font-bold transition ${
                  r.id === selectedRouteId
                    ? "bg-[#071a36] text-white border-[#071a36] shadow-sm"
                    : "bg-sky-50/80 text-[#071a36] border-sky-200 hover:bg-sky-100"
                }`}
              >
                <span
                  className="w-2.5 h-1.5 rounded-full"
                  style={{ backgroundColor: ROUTE_LINE_COLORS[i % ROUTE_LINE_COLORS.length] }}
                />
                {r.name}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
