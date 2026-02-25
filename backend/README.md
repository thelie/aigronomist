# Aigronomist — Backend

FastAPI backend with Celery workers for the Aigronomist crop yield prediction platform.

## Stack

| Component | Technology |
|---|---|
| API framework | FastAPI (Python 3.12) |
| ORM / migrations | SQLAlchemy 2 + Alembic |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Task queue | Celery + Redis |
| ML model | XGBoost (`ml/model_baseline.joblib`) |
| AI prescriptions | Anthropic Claude `claude-sonnet-4-6` |
| HTTP client | httpx |
| Package manager | uv |

## Getting Started

```bash
cd backend

# Install dependencies
uv sync

# Copy and configure environment
cp ../.env.example ../.env   # then set ANTHROPIC_API_KEY, JWT_SECRET, etc.

# Run development server (requires PostgreSQL + Redis running)
uv run uvicorn app.main:app --reload

# Or run everything via Docker Compose from the root
docker compose up
```

API auto-docs available at http://localhost:8000/docs

## Project Layout

```
backend/
├── app/
│   ├── main.py            FastAPI app + router registration
│   ├── config.py          Settings (reads from .env)
│   ├── db.py              SQLAlchemy engine + session + Base
│   ├── celery_app.py      Celery instance + task module includes
│   ├── auth/
│   │   ├── utils.py       JWT + bcrypt helpers
│   │   └── dependencies.py  get_current_user FastAPI dependency
│   ├── models/            SQLAlchemy models
│   │   ├── organization.py
│   │   ├── user.py        UserRole enum (agronomist | farmer)
│   │   ├── farm.py
│   │   ├── field.py
│   │   ├── satellite.py   SatelliteObservation
│   │   ├── weather.py     WeatherSnapshot
│   │   ├── soil.py        SoilProfile
│   │   ├── prediction.py  YieldPrediction
│   │   └── prescription.py
│   ├── routers/           FastAPI route handlers
│   │   ├── auth.py        /auth/*
│   │   ├── farms.py       /farms/*
│   │   ├── fields.py      /farms/{id}/fields, /fields/*
│   │   ├── satellite.py   /fields/{id}/ndvi, /satellite/refresh
│   │   ├── weather.py     /fields/{id}/weather
│   │   ├── soil.py        /fields/{id}/soil
│   │   ├── prediction.py  /fields/{id}/prediction
│   │   └── prescription.py /fields/{id}/prescriptions
│   ├── schemas/           Pydantic request/response models
│   ├── services/          Pure business logic (no HTTP context)
│   │   ├── sentinel.py    NDVI/NDWI computation + STAC search
│   │   ├── weather.py     Open-Meteo fetch + GDD computation
│   │   ├── soilgrids.py   SoilGrids v2 fetch + pedotransfer fn
│   │   ├── prediction.py  Feature vector assembly + XGBoost inference
│   │   └── prescription.py  Claude API prescription generation
│   └── tasks/             Celery async tasks
│       ├── satellite.py   update_field_ndvi
│       ├── weather.py     update_field_weather
│       ├── soil.py        fetch_field_soil
│       ├── prediction.py  run_field_prediction
│       └── prescription.py generate_field_prescription
├── ml/
│   ├── train.py           Training script (synthetic agronomic data)
│   ├── model_baseline.joblib  Pre-trained XGBoost model
│   └── model_meta.json    Feature names + RMSE metadata
├── alembic/               Database migrations
│   └── versions/
│       └── 0001_initial_schema.py
└── tests/                 pytest test suite (140 tests)
```

## Running Tests

Tests use an in-memory SQLite database — no external services required.

```bash
uv run pytest                    # all tests
uv run pytest tests/test_acceptance.py -v   # acceptance/E2E tests only
uv run pytest -k "satellite"     # filter by name
uv run pytest --tb=short -q      # compact output
```

## Database Migrations

```bash
# Apply all migrations (requires live PostgreSQL)
uv run alembic upgrade head

# Create a new migration after model changes
uv run alembic revision --autogenerate -m "describe change"
```

## Celery Worker

```bash
# Start worker (requires Redis)
uv run celery -A app.celery_app:celery worker --loglevel=info

# Monitor tasks
uv run celery -A app.celery_app:celery flower
```

## Retraining the ML Model

The baseline model is trained on synthetic agronomic data. To retrain:

```bash
uv run python ml/train.py
```

**Feature vector (11 features):**
`ndvi_mean_last4w`, `ndvi_trend_slope`, `ndwi_mean`, `gdd_cumulative`, `rainfall_mm`, `eto_mm`, `days_since_planting`, `soil_ph`, `soil_oc`, `soil_clay_pct`, `crop_type_encoded`

Supported crop types: `wheat` (0), `corn/maize` (1), `soybean` (2), `rice` (3), other (4)

## Environment Variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis connection string |
| `JWT_SECRET` | Secret key for JWT signing |
| `JWT_ALGORITHM` | Default: `HS256` |
| `JWT_EXPIRE_MINUTES` | Default: 10080 (7 days) |
| `ANTHROPIC_API_KEY` | Required for prescription generation |
