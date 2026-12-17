import React, { useEffect, useRef, useState } from "react";
import {
  MapPin,
  Navigation,
  Calendar,
  Clock,
  Weight,
  Gauge,
  Loader2,
  AlertCircle,
  Sparkles,
  CheckCircle2,
  ArrowLeftRight,
  SlidersHorizontal,
} from "lucide-react";
import { searchLocations } from "../services/api";
import { useDebounce } from "../hooks/useDebounce";

function LocationAutocompleteInput({
  id,
  label,
  placeholder,
  value,
  selectedCoord,
  onChangeText,
  onSelectSuggestion,
  icon: Icon,
  error,
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const debouncedQuery = useDebounce(value, 380);
  const containerRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    if (selectedCoord || !debouncedQuery || debouncedQuery.trim().length < 2) {
      setSuggestions([]);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    searchLocations(debouncedQuery, controller.signal)
      .then((res) => {
        setSuggestions(res);
        setOpen(res.length > 0);
      })
      .catch(() => {
        // Silently ignore aborted/transient autocomplete errors; submit geocodes if needed
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [debouncedQuery, selectedCoord]);

  return (
    <div className="relative" ref={containerRef}>
      <div className="flex items-center justify-between mb-1.5">
        <label
          htmlFor={id}
          className="block text-[11px] font-bold uppercase tracking-wider text-slate-600"
        >
          {label}
        </label>
        {selectedCoord && (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded-md border border-emerald-200 tabular-nums">
            <CheckCircle2 className="w-2.5 h-2.5" />
            {selectedCoord.lat.toFixed(3)}, {selectedCoord.lon.toFixed(3)}
          </span>
        )}
      </div>

      <div className="relative group">
        <Icon className="w-4 h-4 text-sky-600/80 group-focus-within:text-sky-600 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none transition-colors" />
        <input
          id={id}
          type="text"
          value={value}
          onChange={(e) => {
            onChangeText(e.target.value);
            setOpen(true);
          }}
          onFocus={() => {
            if (suggestions.length > 0) setOpen(true);
          }}
          placeholder={placeholder}
          autoComplete="off"
          className={`w-full pl-10 pr-9 py-2.5 text-sm font-medium text-slate-900 bg-white/75 focus:bg-white border rounded-xl shadow-sm focus:outline-none focus:ring-4 transition ${
            error
              ? "border-red-400 focus:ring-red-100"
              : "border-sky-200/80 hover:border-sky-300 focus:border-sky-500 focus:ring-sky-100"
          }`}
        />
        {loading && (
          <Loader2 className="w-4 h-4 text-sky-500 animate-spin absolute right-3 top-1/2 -translate-y-1/2" />
        )}
      </div>
      {error && <p className="mt-1 text-xs font-medium text-red-600">{error}</p>}

      {open && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1.5 w-full bg-white/95 backdrop-blur-xl border border-sky-100 rounded-xl shadow-2xl max-h-56 overflow-y-auto divide-y divide-slate-100 custom-scrollbar">
          {suggestions.map((item, idx) => (
            <li key={`${item.lat}-${item.lon}-${idx}`}>
              <button
                type="button"
                onClick={() => {
                  onSelectSuggestion(item);
                  setOpen(false);
                }}
                className="w-full text-left px-3.5 py-2.5 hover:bg-sky-50 transition flex flex-col gap-0.5"
              >
                <span className="text-sm font-semibold text-slate-900">{item.short_name}</span>
                <span className="text-xs text-slate-500 truncate">{item.display_name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function defaultDateTimeInputs() {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  now.setHours(now.getHours() + 1);
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const dd = String(now.getDate()).padStart(2, "0");
  const hh = String(now.getHours()).padStart(2, "0");
  return {
    date: `${yyyy}-${mm}-${dd}`,
    time: `${hh}:00`,
  };
}

export default function RouteInputForm({ onAnalyze, onLoadDemo, loading, apiError }) {
  const defaults = defaultDateTimeInputs();
  const [originText, setOriginText] = useState("Chicago, IL");
  const [originCoord, setOriginCoord] = useState(null);
  const [destText, setDestText] = useState("Milwaukee, WI");
  const [destCoord, setDestCoord] = useState(null);
  const [departureDate, setDepartureDate] = useState(defaults.date);
  const [departureTime, setDepartureTime] = useState(defaults.time);
  const [loadWeight, setLoadWeight] = useState("36000");
  const [intervalMiles, setIntervalMiles] = useState(25);
  const [errors, setErrors] = useState({});

  const applyPreset = (orig, dest, weight, interval) => {
    setOriginText(orig);
    setOriginCoord(null);
    setDestText(dest);
    setDestCoord(null);
    setLoadWeight(String(weight));
    setIntervalMiles(interval);
    setErrors({});
  };

  const handleSwapEndpoints = () => {
    setOriginText(destText);
    setDestText(originText);
    setOriginCoord(destCoord);
    setDestCoord(originCoord);
    setErrors((prev) => ({ ...prev, origin: undefined, destination: undefined }));
  };

  const validate = () => {
    const next = {};
    if (!originText.trim() || originText.trim().length < 2) {
      next.origin = "Please enter a valid origin city or address.";
    }
    if (!destText.trim() || destText.trim().length < 2) {
      next.destination = "Please enter a valid destination city or address.";
    }
    if (
      originText.trim() &&
      destText.trim() &&
      originText.trim().toLowerCase() === destText.trim().toLowerCase()
    ) {
      next.destination = "Destination must differ from origin.";
    }
    if (!departureDate) next.departureDate = "Select a departure date.";
    if (!departureTime) next.departureTime = "Select a departure time.";

    const parsedWeight = Number(loadWeight);
    if (loadWeight === "" || Number.isNaN(parsedWeight)) {
      next.loadWeight = "Enter a valid numeric truck load weight.";
    } else if (parsedWeight < 0) {
      next.loadWeight = "Load weight cannot be negative.";
    } else if (parsedWeight > 200000) {
      next.loadWeight = "Load weight must not exceed 200,000 lb.";
    }

    if (![10, 25, 50].includes(Number(intervalMiles))) {
      next.intervalMiles = "Select 10, 25, or 50 miles.";
    }

    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!validate()) return;

    const localDt = new Date(`${departureDate}T${departureTime}:00`);
    const isoUtc = Number.isNaN(localDt.getTime())
      ? `${departureDate}T${departureTime}:00Z`
      : localDt.toISOString();

    const originPayload = originCoord
      ? { lat: originCoord.lat, lon: originCoord.lon, label: originCoord.short_name }
      : { query: originText.trim() };
    const destPayload = destCoord
      ? { lat: destCoord.lat, lon: destCoord.lon, label: destCoord.short_name }
      : { query: destText.trim() };

    onAnalyze({
      origin: originPayload,
      destination: destPayload,
      departure_datetime: isoUtc,
      load_weight_lb: Number(loadWeight),
      checkpoint_interval_miles: Number(intervalMiles),
    });
  };

  return (
    <section className="spotter-panel overflow-visible">
      {/* Control Panel Header Bar */}
      <div className="px-5 md:px-6 py-4 border-b border-sky-100/80 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-sky-50 border border-sky-200/70 text-sky-600 flex items-center justify-center shrink-0">
            <SlidersHorizontal className="w-4 h-4" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-[#071a36]">
              Trip &amp; Load Parameters
            </h2>
            <p className="text-xs text-slate-500">
              Dispatch control panel for corridor endpoints, schedule, cargo weight, and forecast sampling
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold text-slate-400 inline-flex items-center gap-1 mr-1">
            <Sparkles className="w-3 h-3 text-sky-500" />
            Presets:
          </span>
          <button
            type="button"
            onClick={() => applyPreset("Chicago, IL", "Milwaukee, WI", 36000, 25)}
            className="text-xs px-2.5 py-1 rounded-lg bg-sky-50/90 hover:bg-sky-100 text-sky-900 border border-sky-200/70 font-medium transition"
          >
            Chicago → Milwaukee
          </button>
          <button
            type="button"
            onClick={() => applyPreset("Denver, CO", "Cheyenne, WY", 44000, 25)}
            className="text-xs px-2.5 py-1 rounded-lg bg-sky-50/90 hover:bg-sky-100 text-sky-900 border border-sky-200/70 font-medium transition"
          >
            Denver → Cheyenne (44k lb)
          </button>
          <button
            type="button"
            onClick={() => applyPreset("Dallas, TX", "Austin, TX", 32000, 50)}
            className="text-xs px-2.5 py-1 rounded-lg bg-sky-50/90 hover:bg-sky-100 text-sky-900 border border-sky-200/70 font-medium transition"
          >
            Dallas → Austin
          </button>
          {onLoadDemo && (
            <button
              type="button"
              onClick={onLoadDemo}
              className="text-xs px-2.5 py-1 rounded-lg bg-[#071a36] hover:bg-[#0c315e] text-sky-200 border border-sky-400/30 font-semibold transition"
              title="Load isolated 6-category simulated weather demo without calling live weather APIs"
            >
              6-Category Risk Demo
            </button>
          )}
        </div>
      </div>

      <form onSubmit={handleSubmit} noValidate className="p-5 md:p-6 space-y-5">
        {/* Row 1: Corridor Endpoints + Departure Schedule */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div className="lg:col-span-7 grid grid-cols-1 md:grid-cols-[1fr_auto_1fr] gap-3 items-start">
            <LocationAutocompleteInput
              id="origin-input"
              label="01 · Origin"
              placeholder="e.g. Chicago, IL"
              value={originText}
              selectedCoord={originCoord}
              onChangeText={(txt) => {
                setOriginText(txt);
                setOriginCoord(null);
              }}
              onSelectSuggestion={(item) => {
                setOriginText(item.short_name);
                setOriginCoord(item);
              }}
              icon={MapPin}
              error={errors.origin}
            />

            <div className="hidden md:flex pt-7 justify-center">
              <button
                type="button"
                onClick={handleSwapEndpoints}
                title="Swap origin and destination"
                aria-label="Swap origin and destination"
                className="p-2 rounded-xl bg-sky-50 hover:bg-sky-100 text-sky-700 border border-sky-200/80 transition"
              >
                <ArrowLeftRight className="w-4 h-4" />
              </button>
            </div>

            <LocationAutocompleteInput
              id="destination-input"
              label="02 · Destination"
              placeholder="e.g. Milwaukee, WI"
              value={destText}
              selectedCoord={destCoord}
              onChangeText={(txt) => {
                setDestText(txt);
                setDestCoord(null);
              }}
              onSelectSuggestion={(item) => {
                setDestText(item.short_name);
                setDestCoord(item);
              }}
              icon={Navigation}
              error={errors.destination}
            />
          </div>

          <div className="lg:col-span-5 grid grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="departure-date"
                className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1.5"
              >
                03 · Departure Date
              </label>
              <div className="relative">
                <Calendar className="w-4 h-4 text-sky-600/80 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="departure-date"
                  type="date"
                  value={departureDate}
                  onChange={(e) => setDepartureDate(e.target.value)}
                  className={`w-full pl-10 pr-3 py-2.5 text-sm font-medium text-slate-900 bg-white/75 focus:bg-white border rounded-xl shadow-sm focus:outline-none focus:ring-4 transition ${
                    errors.departureDate
                      ? "border-red-400 focus:ring-red-100"
                      : "border-sky-200/80 hover:border-sky-300 focus:border-sky-500 focus:ring-sky-100"
                  }`}
                />
              </div>
              {errors.departureDate && (
                <p className="mt-1 text-xs font-medium text-red-600">{errors.departureDate}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="departure-time"
                className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1.5"
              >
                04 · Departure Time
              </label>
              <div className="relative">
                <Clock className="w-4 h-4 text-sky-600/80 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="departure-time"
                  type="time"
                  value={departureTime}
                  onChange={(e) => setDepartureTime(e.target.value)}
                  className={`w-full pl-10 pr-3 py-2.5 text-sm font-medium text-slate-900 bg-white/75 focus:bg-white border rounded-xl shadow-sm focus:outline-none focus:ring-4 transition ${
                    errors.departureTime
                      ? "border-red-400 focus:ring-red-100"
                      : "border-sky-200/80 hover:border-sky-300 focus:border-sky-500 focus:ring-sky-100"
                  }`}
                />
              </div>
              {errors.departureTime && (
                <p className="mt-1 text-xs font-medium text-red-600">{errors.departureTime}</p>
              )}
            </div>
          </div>
        </div>

        {/* Row 2: Cargo Weight, Sampling Interval & Analyze CTA */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-4 border-t border-sky-100/80 items-start">
          <div>
            <label
              htmlFor="load-weight"
              className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1.5"
            >
              05 · Truck Load Weight (lb)
            </label>
            <div className="relative">
              <Weight className="w-4 h-4 text-sky-600/80 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="load-weight"
                type="number"
                min="0"
                max="200000"
                step="500"
                value={loadWeight}
                onChange={(e) => setLoadWeight(e.target.value)}
                placeholder="e.g. 36000"
                className={`w-full pl-10 pr-10 py-2.5 text-sm font-bold tabular-nums text-slate-900 bg-white/75 focus:bg-white border rounded-xl shadow-sm focus:outline-none focus:ring-4 transition ${
                  errors.loadWeight
                    ? "border-red-400 focus:ring-red-100"
                    : "border-sky-200/80 hover:border-sky-300 focus:border-sky-500 focus:ring-sky-100"
                }`}
              />
              <span className="absolute right-3.5 top-1/2 -translate-y-1/2 text-xs font-bold text-slate-400">
                lb
              </span>
            </div>
            {errors.loadWeight ? (
              <p className="mt-1 text-xs font-medium text-red-600">{errors.loadWeight}</p>
            ) : (
              <p className="mt-1.5 text-[11px] text-slate-500">
                Wind overrides apply above <strong>30,000 lb</strong> (45–54 mph) and{" "}
                <strong>40,000 lb</strong> (35–44 mph).
              </p>
            )}
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-1.5">
              06 · Weather Checkpoint Interval
            </label>
            <div className="grid grid-cols-3 gap-1.5 bg-sky-50/80 p-1 rounded-xl border border-sky-200/70">
              {[10, 25, 50].map((val) => {
                const active = Number(intervalMiles) === val;
                return (
                  <button
                    key={val}
                    type="button"
                    onClick={() => setIntervalMiles(val)}
                    className={`py-2 px-3 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                      active
                        ? "bg-[#071a36] text-white shadow-sm"
                        : "text-slate-600 hover:text-slate-900 hover:bg-white/90"
                    }`}
                  >
                    <Gauge className="w-3.5 h-3.5 opacity-80" />
                    {val} mi
                  </button>
                );
              })}
            </div>
            {errors.intervalMiles ? (
              <p className="mt-1 text-xs font-medium text-red-600">{errors.intervalMiles}</p>
            ) : (
              <p className="mt-1.5 text-[11px] text-slate-500">
                Samples arrival-time forecasts along each corridor.
              </p>
            )}
          </div>

          <div className="flex flex-col md:pt-[22px]">
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-5 rounded-xl bg-gradient-to-r from-[#0284c7] via-[#0369a1] to-[#071a36] hover:from-[#0369a1] hover:to-[#040d1d] disabled:opacity-65 text-white font-bold text-sm shadow-lg shadow-sky-950/20 hover:shadow-xl hover:-translate-y-0.5 active:translate-y-0 transition-all flex items-center justify-center gap-2 h-[42px]"
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Analyzing Routes &amp; Weather...
                </>
              ) : (
                "Analyze Routes"
              )}
            </button>
            <p className="mt-1.5 text-[11px] text-slate-400 text-center md:text-right">
              Evaluates 3 alternative corridors at checkpoint ETAs
            </p>
          </div>
        </div>

        {apiError && (
          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 flex items-start gap-2.5 text-sm text-red-800">
            <AlertCircle className="w-4 h-4 text-red-600 mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold">Route Analysis Failed</p>
              <p className="text-xs text-red-700 mt-0.5">{apiError}</p>
            </div>
          </div>
        )}
      </form>
    </section>
  );
}
