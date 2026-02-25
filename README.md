# Aigronomist

A web application for agronomists and farmers to predict crop yields and generate actionable prescriptions using satellite imagery, weather forecasts, and AI.

## Architecture

```
frontend/    Next.js 15 + TypeScript + Leaflet + shadcn/ui + Recharts
backend/     FastAPI + PostgreSQL/PostGIS + Celery + Redis
ml/          XGBoost yield prediction model
```

Entity hierarchy: **Organizations → Farms → Fields**

User roles: **Agronomist** (manages multiple farms, invites members) | **Farmer** (read-only access to their org's data)

## Quick Start

### Prerequisites
- Docker + Docker Compose
- `bun` for frontend development
- `uv` for backend development

### 1. Configure environment
```bash
cp .env.example .env
# Set ANTHROPIC_API_KEY and change JWT_SECRET / AUTH_SECRET
```

### 2. Start all services
```bash
docker compose up
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Interactive API docs | http://localhost:8000/docs |

### 3. Local development (without Docker)

**Backend:**
```bash
cd backend
uv run uvicorn app.main:app --reload
```

**Frontend:**
```bash
cd frontend
bun run dev
```

## Testing

**Backend** (140 tests, SQLite in-memory — no Docker needed):
```bash
cd backend
uv run pytest
```

**Frontend** (33 tests, Vitest + React Testing Library):
```bash
cd frontend
bun run test
```

## API Reference

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register new org + agronomist user |
| POST | `/auth/login` | Login → JWT token |
| GET | `/auth/me` | Current user info |
| POST | `/auth/members` | Invite member to org (agronomist only) |

### Farms
| Method | Endpoint | Description |
|---|---|---|
| GET | `/farms` | List org's farms |
| POST | `/farms` | Create farm (agronomist only) |
| GET/PUT/DELETE | `/farms/{id}` | Farm detail / update / delete |

### Fields
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/farms/{id}/fields` | List / create fields |
| GET/PUT/DELETE | `/fields/{id}` | Field detail / update / delete |
| GET | `/fields/{id}/geojson` | GeoJSON Feature for Leaflet |

### Satellite (NDVI)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/fields/{id}/satellite/refresh` | Enqueue Celery task → Sentinel-2 NDVI fetch |
| GET | `/fields/{id}/satellite/refresh/{task_id}` | Task status (pending/success/failure) |
| GET | `/fields/{id}/ndvi` | NDVI timeseries |

### Weather
| Method | Endpoint | Description |
|---|---|---|
| POST | `/fields/{id}/weather/refresh` | Enqueue weather fetch task |
| GET | `/fields/{id}/weather` | Historical + 16-day forecast |

### Soil
| Method | Endpoint | Description |
|---|---|---|
| GET | `/fields/{id}/soil` | Soil profile (SoilGrids v2) |
| POST | `/fields/{id}/soil/refresh` | Trigger soil re-fetch |

### Prediction
| Method | Endpoint | Description |
|---|---|---|
| GET | `/fields/{id}/prediction` | Yield prediction history |
| POST | `/fields/{id}/prediction/run` | Run XGBoost prediction |

### Prescriptions
| Method | Endpoint | Description |
|---|---|---|
| GET | `/fields/{id}/prescriptions` | Prescription history |
| POST | `/fields/{id}/prescriptions/generate` | Generate Claude prescription |

## Data Sources

| Source | Purpose | Auth |
|---|---|---|
| Sentinel-2 (Element84 STAC) | NDVI/NDWI satellite imagery | None |
| Open-Meteo | Weather history + 16-day forecast + ETo | None |
| SoilGrids v2 | Soil texture, pH, organic carbon (0–30 cm) | None |
| Anthropic Claude API (`claude-sonnet-4-6`) | Prescription generation | API key |

## ML Model

`backend/ml/model_baseline.joblib` — XGBoost regressor (test RMSE ≈ 0.44 t/ha).

**Feature vector (11 features):**
`ndvi_mean_last4w`, `ndvi_trend_slope`, `ndwi_mean`, `gdd_cumulative`, `rainfall_mm`, `eto_mm`, `days_since_planting`, `soil_ph`, `soil_oc`, `soil_clay_pct`, `crop_type_encoded`

**Supported crop types:** wheat, corn/maize, soybean, rice (+ "other")

To retrain on updated synthetic data:
```bash
cd backend
uv run python ml/train.py
```

## Project Structure

```
aigronomist/
├── frontend/
│   ├── app/
│   │   ├── (app)/dashboard/    Dashboard page (NDVI, weather, yield, prescription)
│   │   ├── (app)/map/          Leaflet map with draw controls
│   │   └── (auth)/login/       Login page
│   ├── components/
│   │   ├── dashboard/          NdviChart, WeatherWidget, YieldForecastCard, PrescriptionCard
│   │   └── map/                FieldMap, DrawControl, FieldPopup, CreateFieldModal
│   └── lib/api.ts              API client
├── backend/
│   ├── app/
│   │   ├── main.py             FastAPI entry point (all routers registered)
│   │   ├── models/             SQLAlchemy models (8 tables)
│   │   ├── routers/            auth, farms, fields, satellite, weather, soil, prediction, prescription
│   │   ├── schemas/            Pydantic request/response schemas
│   │   ├── services/           sentinel, weather, soilgrids, prediction, prescription
│   │   ├── tasks/              Celery tasks: satellite, weather, soil, prediction, prescription
│   │   └── auth/               JWT utils + FastAPI dependencies
│   ├── ml/
│   │   ├── train.py            Training script
│   │   ├── model_baseline.joblib
│   │   └── model_meta.json     Feature names + RMSE metadata
│   ├── alembic/                DB migrations
│   └── tests/                  140 pytest tests
├── docs/plans/                 Implementation plans
└── docker-compose.yml
```

## Roadmap

**Phase 2 (next):**
- Anomaly detection alerts (Z-score NDVI baseline)
- IoT sensor ingest endpoint
- Drone COG upload → Cloudflare R2 → Titiler tile viewer

**Phase 3:**
- NASA/IBM Prithvi crop segmentation
- Segment Anything Model (SAM) drone boundary detection
- Mobile PWA
