import React, { useState } from "react";
import Header from "./components/Header";
import WeatherBackdrop from "./components/WeatherBackdrop";
import DashboardPage from "./pages/DashboardPage";

export default function App() {
  const [telemetryRequestId, setTelemetryRequestId] = useState(0);

  return (
    <div className="min-h-screen flex flex-col relative text-slate-900">
      <WeatherBackdrop />
      <Header onTelemetryClick={() => setTelemetryRequestId((id) => id + 1)} />
      <div className="flex-1">
        <DashboardPage telemetryRequestId={telemetryRequestId} />
      </div>
      <footer className="border-t border-white/70 bg-white/75 backdrop-blur-xl py-4 mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500">
          <span className="font-semibold text-[#071a36]">
            Spotter Weather Intelligence &amp; Smart Truck Routing
          </span>
          <span>
            Routing: OpenRouteService (driving-hgv) / OSRM • Geocoding: Nominatim / Photon • Weather: Open-Meteo / MET Norway
          </span>
        </div>
      </footer>
    </div>
  );
}
