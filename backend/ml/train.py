"""
Train a baseline XGBoost yield prediction model on synthetic agronomic data.

Feature vector (11 features):
  0  ndvi_mean_last4w   - mean NDVI over last 4 weeks before harvest (0-1)
  1  ndvi_trend_slope   - linear trend slope of NDVI over season (per day)
  2  ndwi_mean          - mean NDWI over season (-1 to 1)
  3  gdd_cumulative     - cumulative growing degree days since planting
  4  rainfall_mm        - cumulative rainfall since planting (mm)
  5  eto_mm             - cumulative ETo since planting (mm)
  6  days_since_planting
  7  soil_ph
  8  soil_oc            - soil organic carbon (g/kg)
  9  soil_clay_pct
  10 crop_type_encoded  - 0=wheat, 1=corn, 2=soybean, 3=rice, 4=other

Target: yield in t/ha

Run this script once to generate ml/model_baseline.joblib:
  uv run python ml/train.py
"""
from __future__ import annotations

import json
import pathlib
import sys

import joblib
import numpy as np
from xgboost import XGBRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error

# ---------------------------------------------------------------------------
# Synthetic dataset generation (realistic agronomic relationships)
# ---------------------------------------------------------------------------

CROP_BASE_YIELDS = {0: 5.5, 1: 9.0, 2: 3.5, 3: 6.0, 4: 4.0}  # t/ha by crop type
N_SAMPLES = 5000
RANDOM_SEED = 42


def generate_synthetic_dataset(n: int = N_SAMPLES, seed: int = RANDOM_SEED):
    rng = np.random.default_rng(seed)

    crop_type = rng.integers(0, 5, n)
    days_since_planting = rng.uniform(90, 200, n)
    gdd_cumulative = days_since_planting * rng.uniform(7, 14, n)  # 7-14 GDD/day
    rainfall_mm = rng.uniform(100, 800, n)
    eto_mm = days_since_planting * rng.uniform(2.5, 5.5, n)

    # NDVI: correlated with crop health (affected by rainfall and GDD)
    water_stress = np.clip((rainfall_mm - 400) / 400, -1, 1)
    ndvi_mean_last4w = np.clip(0.5 + 0.25 * water_stress + rng.normal(0, 0.05, n), 0.1, 0.95)
    ndvi_trend_slope = (ndvi_mean_last4w - 0.3) / days_since_planting + rng.normal(0, 0.001, n)
    ndwi_mean = np.clip(water_stress * 0.3 + rng.normal(0, 0.1, n), -0.8, 0.5)

    soil_ph = rng.uniform(5.0, 8.0, n)
    soil_oc = rng.uniform(5, 40, n)  # g/kg
    soil_clay_pct = rng.uniform(10, 60, n)

    # Yield model (t/ha): base + effects + noise
    base = np.array([CROP_BASE_YIELDS[c] for c in crop_type])

    # NDVI effect (healthy vegetation → higher yield)
    ndvi_effect = (ndvi_mean_last4w - 0.5) * 4.0

    # Water balance effect (optimal ~400mm)
    optimal_rain = 400 + np.array([50 * c for c in crop_type])
    water_effect = -0.005 * (rainfall_mm - optimal_rain) ** 2 / 1000

    # GDD effect (diminishing returns)
    gdd_effect = 0.001 * np.sqrt(np.clip(gdd_cumulative, 0, 3000))

    # Soil quality effect
    ph_effect = -0.3 * (soil_ph - 6.5) ** 2
    oc_effect = 0.02 * soil_oc

    noise = rng.normal(0, 0.4, n)

    yield_t_ha = np.clip(base + ndvi_effect + water_effect + gdd_effect + ph_effect + oc_effect + noise, 0.5, 20.0)

    X = np.column_stack([
        ndvi_mean_last4w,
        ndvi_trend_slope,
        ndwi_mean,
        gdd_cumulative,
        rainfall_mm,
        eto_mm,
        days_since_planting,
        soil_ph,
        soil_oc,
        soil_clay_pct,
        crop_type,
    ])

    return X, yield_t_ha


# ---------------------------------------------------------------------------
# Train and save
# ---------------------------------------------------------------------------

FEATURE_NAMES = [
    "ndvi_mean_last4w",
    "ndvi_trend_slope",
    "ndwi_mean",
    "gdd_cumulative",
    "rainfall_mm",
    "eto_mm",
    "days_since_planting",
    "soil_ph",
    "soil_oc",
    "soil_clay_pct",
    "crop_type_encoded",
]

CROP_TYPE_MAP = {
    "wheat": 0, "corn": 1, "maize": 1,
    "soybean": 2, "soybeans": 2,
    "rice": 3,
}


def train():
    output_dir = pathlib.Path(__file__).parent
    model_path = output_dir / "model_baseline.joblib"
    meta_path = output_dir / "model_meta.json"

    print("Generating synthetic training data...")
    X, y = generate_synthetic_dataset()

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print("Training XGBoost model...")
    model = XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)

    y_pred = model.predict(X_test)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    print(f"Test RMSE: {rmse:.3f} t/ha")

    joblib.dump(model, model_path)
    print(f"Model saved to {model_path}")

    # Save metadata for the inference service
    meta = {
        "feature_names": FEATURE_NAMES,
        "crop_type_map": CROP_TYPE_MAP,
        "rmse_t_ha": rmse,
        "confidence_multiplier": 1.645,  # ~90% CI: ±1.645 * rmse
    }
    meta_path.write_text(json.dumps(meta, indent=2))
    print(f"Metadata saved to {meta_path}")


if __name__ == "__main__":
    train()
