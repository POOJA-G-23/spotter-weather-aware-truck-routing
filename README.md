# Spotter — Weather-Aware Truck Routing System

A full-stack **React.js + Django REST Framework** dispatch safety and truck-routing platform. Given an origin, destination, scheduled departure date/time, cargo weight (lb), and weather sampling interval (`10`, `25`, or `50` miles), the system generates three alternative driving routes, fetches **arrival-time weather forecasts** at every checkpoint, classifies weather and cargo-load hazards, recommends the safest route via a strict lexicographic safety priority, and visualizes corridor hazards on an interactive **Leaflet map** and **0–48 hour weather heatmap**.

---

## Table of Contents
1. [Project Objective](#1-project-objective)
2. [Technology Stack](#2-technology-stack)
3. [System Architecture](#3-system-architecture)
4. [API Integrations & Environment Variables](#4-api-integrations--environment-variables)
5. [Weather Risk Classification & Boundary Convention](#5-weather-risk-classification--boundary-convention)
6. [Load-Based Risk Rules](#6-load-based-risk-rules)
7. [Route Recommendation Algorithm](#7-route-recommendation-algorithm)
8. [Installation & Local Execution](#8-installation--local-execution)
9. [Testing](#9-testing)
10. [Deployment Guide (Render + Vercel)](#10-deployment-guide-render--vercel)
11. [Loom Walkthrough Script (5–10 Minutes)](#11-loom-walkthrough-script-510-minutes)

---

## 1. Project Objective

Commercial truck drivers and dispatchers face asymmetric weather hazards—especially high crosswinds with heavy or tall cargo, heavy rainfall, and snowstorms. Shortest travel time alone is unsafe when a corridor crosses severe weather at the truck's **estimated arrival time (ETA)**.

Spotter Weather-Aware Truck Routing solves this by:
- Generating **up to 3 distinct real driving routes** (never fabricated or duplicated).
- Sampling geographical checkpoints every **10, 25, or 50 miles** along each route.
- Matching each checkpoint's **cumulative ETA** to hourly weather forecasts (never substituting current weather for future ETAs).
- Evaluating **wind speed (mph)**, **rainfall (in/hr)**, **snowfall (in/hr)**, and **cargo load weight (lb)**.
- Ranking routes using a **strict lexicographic safety priority** and prominently flagging `No Travel` conditions.
- Providing an interactive **Leaflet corridor map**, a **0–48 hour forecast slider**, and a **live weather heatmap**.

---

## 2. Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, JavaScript, Vite, Tailwind CSS, Leaflet.js (`leaflet`, `leaflet.heat`), Recharts, Lucide Icons |
| **Backend** | Python 3, Django 5, Django REST Framework, django-cors-headers, python-dotenv, Requests, Gunicorn, WhiteNoise |
| **Database** | SQLite (default; stateless API computation with zero hardcoded credentials) |
| **External APIs** | OpenRouteService (`driving-hgv`), OpenStreetMap Nominatim, Open-Meteo (with MET Norway Locationforecast 2.0 fallback & OSRM fallback for >100 km alternative limits) |

---

## 3. System Architecture

```text
spotter-weather-aware-truck-routing/
├── backend/
│   ├── config/                # Django settings, CORS, URLs, WSGI/ASGI
│   ├── routing/               # Nominatim geocoding, ORS/OSRM routing, Haversine checkpoint sampling
│   ├── weather/               # Open-Meteo batched forecasts, unit conversions, MET Norway fallback
│   ├── risk_engine/           # Wind/rain/snow classification & truck load override rules
│   ├── recommendations/       # Route risk aggregation, lexicographic ranking, 0-48h heatmap builder
│   ├── manage.py
│   ├── requirements.txt
│   ├── Procfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/        # RouteInputForm, RecommendationBanner, RouteComparisonCards, RouteMap, WeatherHeatmapPanel, CheckpointTable
│   │   ├── pages/             # DashboardPage
│   │   ├── services/          # REST API client (api.js)
│   │   ├── hooks/             # Debounce hook for location autocomplete
│   │   └── utils/             # Risk palette, duration/timestamp formatters
│   ├── package.json
│   ├── vercel.json
│   └── .env.example
└── README.md
```

### REST API Endpoints
- `GET /api/health/` — Service health check.
- `GET /api/routing/geocode/?q=<query>&limit=5` — OpenStreetMap Nominatim location autocomplete.
- `POST /api/routing/routes/` — Generate up to 3 alternative driving routes.
- `POST /api/routing/checkpoints/` — Sample checkpoints at 10/25/50-mile intervals with ETAs.
- `POST /api/weather/forecast/` — Retrieve ETA-matched hourly weather forecasts.
- `POST /api/weather/heatmap/` — Retrieve 0–48 hour forecast frames along corridor points.
- `POST /api/risk/classify/` — Evaluate wind/rain/snow + load-weight risk for a checkpoint.
- `GET /api/risk/rules/` — Inspect documented risk thresholds and load rules.
- `POST /api/recommendations/compare/` — Compare routes using the lexicographic engine.
- `POST /api/recommendations/analyze/` — End-to-end analysis powering the dashboard.

---

## 4. API Integrations & Environment Variables

### Obtaining an OpenRouteService Key (`ORS_API_KEY`)
1. Sign up for a free developer account at [openrouteservice.org/dev/#/signup](https://openrouteservice.org/dev/#/signup).
2. Generate a standard API token from your dashboard.
3. Copy `backend/.env.example` to `backend/.env` and set:
   ```env
   ORS_API_KEY=your_openrouteservice_api_key_here
   ```

### Transparent Routing & Weather Fallbacks
- **OpenRouteService (`driving-hgv`)** restricts native `alternative_routes` requests to corridors under **100 km (~62 miles)** on the public API. For longer interstate corridors (or if `ORS_API_KEY` is not yet configured), the backend automatically queries distinct ORS route preferences/corridors and, when enabled (`ROUTING_ENABLE_OSRM_FALLBACK=true`), supplements with real **OSRM** alternatives. If fewer than 3 distinct corridors exist, the response reports `returned_count` and a transparent warning without fabricating routes.
- **Open-Meteo** requires no API key and is queried in coordinate batches with `wind_speed_unit=mph` and `precipitation_unit=inch` (plus dynamic `hourly_units` verification). If Open-Meteo's shared public daily quota (`HTTP 429`) or service outage occurs, the backend seamlessly falls back to **MET Norway Locationforecast 2.0** (`api.met.no`, no API key required) and converts `m/s -> mph` and `mm -> in/hr`.
- **Missing Forecasts**: If a checkpoint ETA or slider hour falls outside available forecast timestamps or contains null values, the backend sets `forecast_available: false` and marks risk as `Unknown`—never silently substituting current weather.

---

## 5. Weather Risk Classification & Boundary Convention

To eliminate gaps or overlaps for continuous decimal measurements, thresholds use consistent **half-open lower-inclusive intervals `[low, high)`**, with inclusive upper bounds on Severe precipitation because `No Travel` is strictly `>`:

| Risk Level | Wind Speed (mph) | Rainfall (in/hr) | Snowfall (in/hr) | Map Color |
| --- | --- | --- | --- | --- |
| **Low** | `< 25` | `< 0.10` | `< 0.5` | Green (`#16a34a`) |
| **Moderate** | `25 to < 35` | `0.10 to < 0.25` | `0.5 to < 1.0` | Yellow (`#eab308`) |
| **High** | `35 to < 45` | `0.25 to < 0.50` | `1.0 to < 2.0` | Orange (`#f97316`) |
| **Severe** | `45 to < 55` | `0.50 to <= 1.00` | `2.0 to <= 3.0` | Red (`#ef4444`) |
| **No Travel** | `>= 55` | `> 1.00` | `> 3.0` | Dark Red (`#7f1d1d`) |

Each checkpoint's base `weather_risk` is the **highest** risk across wind, rainfall, and snowfall.

---

## 6. Load-Based Risk Rules

Cargo weight overrides wind risk when applicable (and never downgrades a higher precipitation risk):
1. **Wind `>= 55 mph`** → **No Travel** for any load weight.
2. **Wind `45–54 mph` (`[45, 55)`) AND load `> 30,000 lb`** → **No Travel**.
3. **Wind `35–44 mph` (`[35, 45)`) AND load `> 40,000 lb`** → **Severe**.

Every checkpoint stores both `weather_risk` and `load_adjusted_risk`, along with human-readable `reason` strings explaining any load-rule escalation.

---

## 7. Route Recommendation Algorithm

Each checkpoint owns a Voronoi corridor span (`segment_miles`) around its location so `sum(segment_miles) == total_distance_miles`. Routes are compared strictly using a **lexicographic tuple** (never an arbitrary weighted sum):

1. **No Travel Gate**: Routes with `0` No-Travel checkpoints strictly outrank routes with `>= 1` No-Travel checkpoint.
2. **Fewest Severe-risk miles**.
3. **Fewest High-risk miles**.
4. **Lowest average checkpoint risk score** (`Low=1`, `Moderate=2`, `High=3`, `Severe=4`, `No Travel=5`).
5. **Shortest travel time (minutes)**.

If **all** routes contain a `No Travel` checkpoint, the recommendation banner flags `No Safe Route Available` and warns against dispatch. A route with `High`, `Severe`, or `No Travel` exposure is never labeled safe merely because its average risk score is low.

---

## 8. Installation & Local Execution

### Backend Setup (Django)
```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env and add your ORS_API_KEY
python manage.py migrate
python manage.py runserver 8000
```

### Frontend Setup (React + Vite)
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## 9. Testing

Run the full Django unit & API integration test suite (23 tests covering threshold boundaries, load-weight overrides, checkpoint distances & ETAs, unit conversions, missing forecasts, lexicographic priority, and API validation):
```bash
cd backend
.\venv\Scripts\python.exe manage.py test risk_engine routing weather recommendations -v 2
```

Verify the frontend production bundle:
```bash
cd frontend
npm run build
```

---

## 10. Deployment Guide (Render + Vercel)

### Backend on Render (or Railway)
1. Create a **Web Service** pointing to the `backend/` root directory.
2. **Build Command**: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
3. **Start Command**: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
4. Set Environment Variables:
   - `DJANGO_SECRET_KEY`: strong random secret
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_ALLOWED_HOSTS`: `<your-render-app>.onrender.com`
   - `CORS_ALLOWED_ORIGINS`: `https://<your-vercel-app>.vercel.app`
   - `ORS_API_KEY`: your OpenRouteService API key
   - `NOMINATIM_USER_AGENT` / `MET_NO_USER_AGENT`: app contact identifier

### Frontend on Vercel
1. Import the repository in Vercel with **Root Directory** set to `frontend`.
2. **Build Command**: `npm run build` | **Output Directory**: `dist`
3. Set Environment Variable:
   - `VITE_API_BASE_URL`: `https://<your-render-app>.onrender.com/api`
4. Deploy (`frontend/vercel.json` is included for SPA rewrites).

---

## 11. Loom Walkthrough Script (5–10 Minutes)

1. **Introduction (0:00–0:45)**: Introduce Spotter Weather-Aware Truck Routing—built with React, Tailwind CSS, Leaflet, Recharts, and Django REST Framework—and open the **Risk & Load Rules** modal to show the exact weather thresholds and cargo-weight overrides.
2. **Entering Origin & Destination (0:45–1:30)**: Type `Chicago, IL` in Origin and `Milwaukee, WI` in Destination, showing live OpenStreetMap Nominatim autocomplete suggestions and coordinate locking.
3. **Selecting Departure Date & Time (1:30–2:00)**: Pick a departure date and time so forecasts evaluate conditions at each checkpoint's future arrival time rather than static current weather.
4. **Entering Truck Load Weight & Interval (2:00–2:45)**: Enter `36,000 lb` (or `44,000 lb` for `Denver, CO -> Cheyenne, WY`) and select the `25 mi` checkpoint interval, then click **Analyze Routes**.
5. **Generating 3 Alternative Routes & Viewing Checkpoints (2:45–4:15)**: Point out the 3 distinct routes on the Leaflet map and click multiple checkpoint markers to inspect the popup (location, distance, ETA, wind/rain/snow, base weather risk, load-adjusted risk, and reason).
6. **Comparing Risk Levels & Understanding the Recommendation (4:15–5:45)**: Walk through the 3 Route Comparison Cards and the Recommendation Banner, highlighting Severe-risk miles, High-risk miles, Average risk score, and how the strict lexicographic priority picks the safest corridor (or flags `No Travel` if unsafe).
7. **Exploring the Weather Heatmap & 0–48h Forecast Slider (5:45–7:15)**: Scrub the **0–48h Forecast Slider** (or press **Play 48h**) to show both the Leaflet map heatmap layer and the Recharts 48-hour corridor peak wind/risk chart updating smoothly in real time.
8. **Checkpoint Table & Architecture Wrap-up (7:15–8:30)**: Filter and sort the **Detailed Checkpoint Breakdown** table, click a row to pan the map, and briefly conclude with test coverage (`manage.py test`) and deployment readiness.
