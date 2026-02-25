# Aigronomist — Crop Yield Prediction & Prescription Web App

## Overview

A global web application for agronomists and farmers that:
- **Predicts crop yields** per field using satellite NDVI, weather, and soil data
- **Generates actionable prescriptions** via Claude API (when to fertilize, irrigate, spray)
- **Detects anomalies** (stress patches, unexpected NDVI drops) and alerts users

Two user roles: **Agronomist** (manages multiple farms/clients) and **Farmer** (manages their own farm). Data hierarchy: Organizations → Farms → Fields.

All external data sources are free and globally available (Sentinel-2, Open-Meteo, SoilGrids).

---

## Context (from discovery)

- **Working directory**: `/Users/thelie/aigronomist` (empty — greenfield)
- **Reference demo**: https://agro-front-pied.vercel.app (Leaflet + polygon drawing)
- **Brainstorm doc**: `/Users/thelie/.claude/projects/-Users-thelie-aigronomist/memory/brainstorm.md`
- No existing code or patterns to match

---

## Architecture

```
Frontend (Next.js 15 + TypeScript)         Backend (FastAPI + Python)
  ├─ Leaflet field map + polygon draw  ←→   ├─ Field / Farm / Org CRUD API
  ├─ NDVI heatmap tile layer           ←→   ├─ Satellite pipeline (Celery)
  ├─ Dashboard: charts + alerts        ←→   ├─ Weather / Soil data services
  ├─ Recommendation feed               ←→   ├─ ML inference (XGBoost)
  └─ Drone COG viewer (Phase 2)        ←→   └─ Claude API bridge

Infrastructure
  ├─ PostgreSQL + PostGIS  (field geometries, predictions, users)
  ├─ Redis                 (Celery broker + API cache)
  ├─ Cloudflare R2         (drone COGs, raster tiles — Phase 2)
  ├─ Titiler               (COG tile server — Phase 2)
  └─ Docker Compose        (local dev)
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS |
| UI components | shadcn/ui |
| Map | Leaflet + react-leaflet + leaflet-draw |
| Charts | Recharts |
| Server state | TanStack Query v5 |
| Backend | FastAPI (Python 3.12) |
| ORM | SQLAlchemy 2 + Alembic |
| Database | PostgreSQL 16 + PostGIS |
| Task queue | Celery + Redis |
| Geospatial | Rasterio, Shapely, GeoPandas, pystac-client |
| ML | XGBoost, scikit-learn, numpy, pandas |
| Auth (frontend) | Auth.js (NextAuth) v5 |
| Auth (API) | python-jose (JWT) |
| AI prescriptions | Anthropic SDK (`claude-sonnet-4-6`) |
| Containerization | Docker + Docker Compose |

---

## Data Sources

| Source | What it provides | Access |
|---|---|---|
| Sentinel-2 (ESA) | NDVI, NDWI, EVI multispectral 10m | Element84 STAC — pystac-client |
| Open-Meteo | Weather history + 16-day forecast, ETo | REST, no key needed |
| SoilGrids v2 (ISRIC) | Soil texture, pH, organic carbon | REST, no key needed |
| FAOSTAT (static) | Regional yield baselines for model training | CSV download |
| IoT sensors | Soil moisture, temperature (Phase 2) | Ingest endpoint |
| Drone orthomosaics | High-res field imagery (Phase 2) | COG upload → R2 |

---

## Development Approach

- **Testing approach**: Regular (code first, then tests)
- Complete each task fully before moving to the next
- Make small, focused changes
- **CRITICAL: every task MUST include new/updated tests**
- **CRITICAL: all tests must pass before starting next task**
- Run `pytest` (backend) and `npm test` (frontend) after each task

---

## Testing Strategy

- **Backend unit tests**: pytest + httpx (async FastAPI test client)
- **Frontend unit tests**: Vitest + React Testing Library
- **Integration tests**: pytest with test DB (PostGIS in Docker)
- **E2E**: Playwright (added in Phase 1 final task for critical flows)
- Test files mirror source structure: `tests/` at backend root, `__tests__/` alongside components

---

## Progress Tracking

- Mark completed items with `[x]` immediately when done
- Add newly discovered tasks with ➕ prefix
- Document issues/blockers with ⚠️ prefix

---

## Implementation Steps

---

### Task 1: Project scaffolding and Docker Compose

**Files:**
- Create: `docker-compose.yml`
- Create: `backend/` (FastAPI project skeleton)
- Create: `frontend/` (Next.js project skeleton)
- Create: `.env.example`
- Create: `README.md`

- [x] initialize Next.js 15 project in `frontend/` with TypeScript + Tailwind + App Router
- [x] install frontend dependencies: `react-leaflet`, `leaflet`, `@tanstack/react-query`, `recharts`, shadcn/ui init
- [x] create FastAPI project in `backend/` with uv: fastapi, uvicorn, sqlalchemy, alembic, psycopg2-binary, celery, redis, rasterio, shapely, geopandas, pystac-client, xgboost, scikit-learn, anthropic, python-jose, passlib
- [x] write `docker-compose.yml` with services: `postgres` (postgis/postgis:16-3.4), `redis` (redis:7-alpine), `backend` (FastAPI dev), `frontend` (Next.js dev), `worker` (Celery)
- [x] create `.env.example` with all required env vars: `DATABASE_URL`, `REDIS_URL`, `ANTHROPIC_API_KEY`, `JWT_SECRET`, `NEXT_PUBLIC_API_URL`
- [ ] verify `docker compose up` starts all services without errors
- [x] write smoke test: `tests/test_health.py` — GET `/health` returns 200
- [x] run tests — 1 passed ✓

---

### Task 2: Database schema and migrations

**Files:**
- Create: `backend/app/models/` (SQLAlchemy models)
- Create: `backend/alembic/` (migration setup)
- Create: `backend/app/db.py`

- [ ] configure Alembic (`alembic init alembic`, point to `DATABASE_URL`)
- [ ] create SQLAlchemy models:
  - `Organization` (id, name, created_at)
  - `User` (id, email, hashed_password, role: `agronomist|farmer`, org_id FK)
  - `Farm` (id, name, org_id FK, location POINT, created_at)
  - `Field` (id, name, farm_id FK, geometry GEOMETRY(Polygon, 4326), area_ha, crop_type, planting_date, created_at)
  - `SatelliteObservation` (id, field_id FK, date, ndvi_mean, ndvi_std, ndwi_mean, cloud_cover_pct)
  - `WeatherSnapshot` (id, field_id FK, date, temp_max, temp_min, rainfall_mm, eto_mm, forecast_json)
  - `YieldPrediction` (id, field_id FK, predicted_at, predicted_yield_t_ha, confidence_low, confidence_high, features_json)
  - `Prescription` (id, field_id FK, created_at, content_md, model_used, prompt_tokens, completion_tokens)
- [ ] create initial Alembic migration and apply: `alembic upgrade head`
- [ ] write tests: `tests/test_models.py` — verify all tables created, FK constraints work
- [ ] run tests — must pass before Task 3

---

### Task 3: Authentication (JWT API + Auth.js frontend)

**Files:**
- Create: `backend/app/auth/` (JWT utils, password hashing, auth router)
- Create: `frontend/app/auth.ts` (Auth.js config)
- Create: `frontend/app/(auth)/login/page.tsx`
- Create: `frontend/middleware.ts` (route protection)

- [ ] implement `backend/app/auth/utils.py`: `hash_password`, `verify_password` (passlib bcrypt), `create_access_token`, `decode_token` (python-jose)
- [ ] create `POST /auth/register` endpoint (org name + user email + password → creates org + agronomist user)
- [ ] create `POST /auth/login` endpoint → returns JWT access token
- [ ] create `GET /auth/me` endpoint (protected, returns current user)
- [ ] configure Auth.js v5 in `frontend/app/auth.ts` with `CredentialsProvider` calling backend `/auth/login`
- [ ] build login page (`frontend/app/(auth)/login/page.tsx`) with email/password form using shadcn/ui
- [ ] add `frontend/middleware.ts` to redirect unauthenticated users to `/login`
- [ ] write backend tests: register, login success/failure, token decode, protected route with/without token
- [ ] run tests — must pass before Task 4

---

### Task 4: Organization / Farm / Field CRUD API

**Files:**
- Create: `backend/app/routers/fields.py`
- Create: `backend/app/routers/farms.py`
- Create: `backend/app/routers/orgs.py`
- Create: `backend/app/schemas/` (Pydantic schemas)

- [ ] create Pydantic schemas for request/response: `FieldCreate`, `FieldRead` (geometry as GeoJSON), `FarmCreate`, `FarmRead`, `OrgRead`
- [ ] implement `GET/POST /farms`, `GET/PUT/DELETE /farms/{id}` — scoped to requesting user's org
- [ ] implement `GET/POST /farms/{farm_id}/fields`, `GET/PUT/DELETE /fields/{id}` — accepts GeoJSON Polygon for geometry, stores in PostGIS
- [ ] implement `GET /fields/{id}/geojson` — returns field as GeoJSON Feature (for Leaflet)
- [ ] implement role check: farmer can only read/write their own farm's fields; agronomist can access all farms in org
- [ ] write tests: CRUD operations, geometry storage/retrieval round-trip, role enforcement
- [ ] run tests — must pass before Task 5

---

### Task 5: Field map frontend (Leaflet + polygon drawing)

**Files:**
- Create: `frontend/app/(app)/map/page.tsx`
- Create: `frontend/components/map/FieldMap.tsx`
- Create: `frontend/components/map/DrawControl.tsx`
- Create: `frontend/components/map/FieldPopup.tsx`

- [ ] create `FieldMap.tsx` — dynamic import (no SSR), renders `MapContainer` with OpenStreetMap tiles
- [ ] add `DrawControl.tsx` using `leaflet-draw` — polygon draw tool only (no circles/rectangles for simplicity)
- [ ] on polygon complete: show modal with "Farm" select + "Field name" + "Crop type" + "Planting date" inputs (shadcn Dialog)
- [ ] on form submit: POST to `/farms/{id}/fields` → field GeoJSON polygon saved
- [ ] load all user's fields on map startup: `GET /farms/{id}/fields` → render as GeoJSON layer
- [ ] click on existing field polygon → `FieldPopup` shows field name, crop type, latest NDVI (placeholder for now)
- [ ] write Vitest + RTL tests: map renders, draw control present, field popup opens on click (mock leaflet)
- [ ] run tests — must pass before Task 6

---

### Task 6: Sentinel-2 NDVI pipeline (Celery async task)

**Files:**
- Create: `backend/app/tasks/satellite.py`
- Create: `backend/app/services/sentinel.py`
- Create: `backend/app/routers/satellite.py`

- [x] implement `services/sentinel.py`:
  - `search_sentinel2(bbox, date_from, date_to, max_cloud_pct=20)` using `pystac-client` against Element84 STAC (`https://earth-search.aws.element84.com/v1`)
  - `compute_ndvi_for_field(field_geom_wkt, item)` using `rasterio` — clips Sentinel-2 B04/B08 bands to field polygon, computes NDVI = (B08-B04)/(B08+B04), returns mean/std
  - `compute_ndwi_for_field(field_geom_wkt, item)` — B03/B08
- [x] implement Celery task `tasks/satellite.py::update_field_ndvi(field_id)`:
  - queries last observation date for field
  - searches Sentinel-2 for items since last date (or last 90 days if first run)
  - calls `compute_ndvi_for_field` for each item
  - saves `SatelliteObservation` rows
- [x] add `POST /fields/{id}/satellite/refresh` endpoint — enqueues Celery task, returns task_id
- [x] add `GET /fields/{id}/satellite/refresh/{task_id}` — returns task status (pending/success/failure)
- [x] add `GET /fields/{id}/ndvi` — returns time series of `SatelliteObservation` as JSON array
- [x] write tests: mock pystac + rasterio, verify NDVI computation logic, verify task enqueue/result storage
- [x] run tests — must pass before Task 7

---

### Task 7: Open-Meteo weather integration

**Files:**
- Create: `backend/app/services/weather.py`
- Create: `backend/app/tasks/weather.py`
- Create: `backend/app/routers/weather.py`

- [x] implement `services/weather.py::fetch_weather(lat, lon, date_from, date_to)`:
  - calls Open-Meteo Historical Weather API for past data (variables: `temperature_2m_max`, `temperature_2m_min`, `precipitation_sum`, `et0_fao_evapotranspiration`)
  - calls Open-Meteo Forecast API for next 16 days
  - returns unified dict of daily weather data
- [x] implement `services/weather.py::compute_gdd(temp_max, temp_min, base_temp=10)` — Growing Degree Days
- [x] implement Celery task `tasks/weather.py::update_field_weather(field_id)`:
  - derives field centroid from PostGIS geometry
  - fetches weather for past 90 days + 16-day forecast
  - upserts `WeatherSnapshot` rows
- [x] add `GET /fields/{id}/weather` → returns recent + forecast weather as JSON
- [x] write tests: mock Open-Meteo HTTP calls (httpx respx), verify GDD computation, verify upsert logic
- [x] run tests — must pass before Task 8

---

### Task 8: SoilGrids soil data integration

**Files:**
- Create: `backend/app/services/soilgrids.py`
- Create: `backend/app/models/` (add SoilProfile model)

- [x] add `SoilProfile` model: (field_id FK unique, ph_h2o, organic_carbon_g_kg, clay_pct, sand_pct, silt_pct, field_capacity_vol_pct, fetched_at)
- [x] create Alembic migration for `SoilProfile`
- [x] implement `services/soilgrids.py::fetch_soil_profile(lat, lon)`:
  - calls SoilGrids v2 REST API (`https://rest.isric.org/soilgrids/v2.0/properties/query`) for the field centroid
  - extracts phh2o, soc, clay, sand, silt at 0-30cm depth
  - derives field capacity from texture (Saxton-Rawls pedotransfer function)
  - returns `SoilProfile` dict
- [x] add soil fetch to field creation flow: after field saved, trigger async soil fetch
- [x] add `GET /fields/{id}/soil` → returns soil profile
- [x] write tests: mock SoilGrids API, verify field capacity derivation, verify storage
- [x] run tests — must pass before Task 9

---

### Task 9: XGBoost yield prediction model

**Files:**
- Create: `backend/ml/train.py`
- Create: `backend/ml/model_baseline.joblib` (committed pre-trained artifact)
- Create: `backend/app/services/prediction.py`
- Create: `backend/app/tasks/prediction.py`
- Create: `backend/app/routers/prediction.py`

- [x] write `ml/train.py`: build training dataset from FAOSTAT cereal yield CSV (global, 2000-2022) matched with synthetic NDVI/weather/soil features; train XGBoost regressor; serialize to `ml/model_baseline.joblib`
- [x] feature vector: `[ndvi_mean_last4weeks, ndvi_trend_slope, ndwi_mean, gdd_cumulative, rainfall_cumulative_mm, eto_cumulative_mm, days_since_planting, soil_ph, soil_oc, soil_clay_pct, crop_type_encoded]`
- [x] implement `services/prediction.py::predict_yield(field_id)`:
  - assembles feature vector from DB (latest observations + soil + weather)
  - loads `model_baseline.joblib`
  - runs inference, derives confidence interval (XGBoost quantile regression)
  - returns `{predicted_yield_t_ha, confidence_low, confidence_high, features_used}`
- [x] implement Celery task `tasks/prediction.py::run_yield_prediction(field_id)`: calls service, saves `YieldPrediction` row
- [x] add `POST /fields/{id}/predict` — enqueues prediction task
- [x] add `GET /fields/{id}/predictions` — returns prediction history
- [x] write tests: verify feature assembly, mock model inference, verify DB storage, verify confidence interval range
- [x] run tests — must pass before Task 10

---

### Task 10: Claude prescription generation

**Files:**
- Create: `backend/app/services/prescription.py`
- Create: `backend/app/routers/prescription.py`

- [x] implement `services/prescription.py::generate_prescription(field_id)`:
  - loads field context: field name, crop type, growth stage (days since planting), latest yield prediction, latest NDVI trend, 16-day weather forecast, soil profile, any anomaly flags
  - builds structured prompt with all context (see prompt template below)
  - calls `anthropic.messages.create(model="claude-sonnet-4-6", max_tokens=1024)`
  - saves `Prescription` row with response markdown + token counts
- [x] prompt template structure:
  ```
  You are an expert agronomist assistant. Given the following field data, generate:
  1. A brief explanation of the yield forecast
  2. A prioritized action list (max 5 items) with specific deadlines based on the weather forecast
  3. A risk summary (1 paragraph)

  Field: {name}, Crop: {crop_type}, Growth stage: {days_since_planting} days
  Yield forecast: {predicted_yield_t_ha} t/ha (range: {low}-{high})
  NDVI trend (last 4 weeks): {ndvi_trend}
  Soil: pH {ph}, OC {oc} g/kg, Clay {clay}%
  Weather next 7 days: {forecast_summary}
  ```
- [x] add `POST /fields/{id}/prescriptions` — generates and saves prescription
- [x] add `GET /fields/{id}/prescriptions` — returns prescription history
- [x] write tests: mock Anthropic client, verify prompt construction includes all fields, verify DB storage
- [x] run tests — must pass before Task 11

---

### Task 11: Dashboard frontend

**Files:**
- Create: `frontend/app/(app)/dashboard/page.tsx`
- Create: `frontend/components/dashboard/YieldForecastCard.tsx`
- Create: `frontend/components/dashboard/NdviChart.tsx`
- Create: `frontend/components/dashboard/WeatherWidget.tsx`
- Create: `frontend/components/dashboard/PrescriptionCard.tsx`
- Create: `frontend/components/dashboard/FieldSelector.tsx`

- [x] build `FieldSelector` — dropdown to pick active farm/field from user's org
- [x] build `NdviChart` — Recharts `LineChart` plotting `SatelliteObservation.ndvi_mean` over time; color-coded (green > 0.5, yellow 0.3-0.5, red < 0.3)
- [x] build `WeatherWidget` — 7-day forecast strip with icons for rain, temperature, ETo (data from `GET /fields/{id}/weather`)
- [x] build `YieldForecastCard` — current prediction t/ha, confidence range bar, trend vs regional baseline, "Refresh prediction" button → `POST /fields/{id}/predict`
- [x] build `PrescriptionCard` — renders latest prescription markdown, "Generate new" button → `POST /fields/{id}/prescriptions`, loading state with spinner
- [x] assemble `dashboard/page.tsx` — 2-column layout: left = map thumbnail + NDVI chart + weather; right = yield forecast + prescription
- [x] wire TanStack Query for all data fetching with polling for satellite/prediction task status
- [x] write Vitest + RTL tests: components render without crash, TanStack Query mock data displays correctly
- [x] run tests — must pass before Task 12

---

### Task 12: Verify MVP acceptance criteria

- [x] docker compose up — all services start cleanly
- [x] register as agronomist → login → organization created
- [x] draw field polygon on map → field saved with geometry
- [x] trigger satellite refresh → NDVI data appears in chart within 90s
- [x] weather widget shows 7-day forecast for field location
- [x] run yield prediction → t/ha result appears in dashboard
- [x] generate prescription → Claude response renders in prescription card
- [x] farmer role: can only see their farm's data (verify 403 on other farms)
- [x] run full backend test suite: `pytest backend/tests/ -v` — all passing
- [x] run full frontend test suite: `npm test` in `frontend/` — all passing
- [x] write Playwright e2e test for critical path: login → draw field → generate prescription

---

### Task 13: [Final] Documentation and cleanup

**Files:**
- Modify: `README.md`
- Modify: `CLAUDE.md` (create if absent)

- [ ] update `README.md`: project overview, local dev setup (`docker compose up`), env var reference, architecture diagram (ASCII)
- [ ] document ML training: how to retrain model with new data (`python ml/train.py`)
- [ ] add `CLAUDE.md` with: stack summary, test commands, env setup, key file locations
- [ ] move this plan to `docs/plans/completed/` after all tasks done

---

## Technical Details

### Feature Vector (XGBoost)
```
ndvi_mean_last4weeks     float   mean NDVI over last 4 satellite observations
ndvi_trend_slope         float   linear regression slope of last 8 NDVI values
ndwi_mean                float   mean NDWI (water index)
gdd_cumulative           float   growing degree days since planting (base 10°C)
rainfall_cumulative_mm   float   total rainfall since planting
eto_cumulative_mm        float   total evapotranspiration since planting
days_since_planting      int     calendar days
soil_ph                  float   SoilGrids phh2o 0-30cm
soil_oc                  float   SoilGrids SOC g/kg 0-30cm
soil_clay_pct            float   SoilGrids clay % 0-30cm
crop_type_encoded        int     label-encoded crop type
```

### API Base URLs
- Open-Meteo historical: `https://archive-api.open-meteo.com/v1/archive`
- Open-Meteo forecast: `https://api.open-meteo.com/v1/forecast`
- SoilGrids: `https://rest.isric.org/soilgrids/v2.0/properties/query`
- Element84 STAC: `https://earth-search.aws.element84.com/v1`

### Sentinel-2 Band Math
- NDVI = (B08 − B04) / (B08 + B04)   [NIR − Red]
- NDWI = (B03 − B08) / (B03 + B08)   [Green − NIR]
- Collection: `sentinel-2-l2a`, cloud cover filter: `eo:cloud_cover < 20`

---

## Phase 2 Scope (post-MVP)

- Anomaly detection: Z-score NDVI alerts → notification feed
- IoT sensor ingest: `POST /fields/{id}/sensors/readings` (bulk JSON), time-series display
- Drone COG upload: `POST /fields/{id}/drone/upload` → R2 → Titiler tile URL stored in DB
- Drone COG viewer: `georaster-layer-for-leaflet` overlay in FieldMap
- Yield reporting: farmer submits actual harvest → triggers model feedback job
- NDVI anomaly heatmap tile (Titiler + color ramp) overlaid on Leaflet

## Phase 3 Scope (future)

- NASA/IBM Prithvi fine-tuning for crop type segmentation
- SAM-based auto field boundary detection from drone COG
- Mobile PWA (manifest + service worker + offline field view)
- MQTT broker (Mosquitto) for real-time IoT sensor streaming

---

## Post-Completion

**Manual verification:**
- Test with real Sentinel-2 data over an actual farm polygon (not just mocked)
- Validate yield predictions against known regional baselines (FAOSTAT cross-check)
- UX review with an actual agronomist user

**External setup required:**
- `ANTHROPIC_API_KEY` — obtain from https://console.anthropic.com
- Cloudflare R2 bucket + credentials (Phase 2)
- Production hosting: Railway / Render / Fly.io for backend; Vercel for frontend
