"""
Yield prediction inference service.

Loads the pre-trained XGBoost model and builds feature vectors
from a field's NDVI observations, weather snapshots, and soil profile.
"""
from __future__ import annotations

import json
import logging
import pathlib
from datetime import date
from typing import Any

import numpy as np
import joblib

logger = logging.getLogger(__name__)

ML_DIR = pathlib.Path(__file__).parent.parent.parent / "ml"
MODEL_PATH = ML_DIR / "model_baseline.joblib"
META_PATH = ML_DIR / "model_meta.json"

# Lazy-loaded singleton
_model = None
_meta: dict[str, Any] = {}


def _load_model():
    global _model, _meta
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Model not found at {MODEL_PATH}. Run ml/train.py first."
            )
        _model = joblib.load(MODEL_PATH)
        _meta = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}
        logger.info("Loaded XGBoost model from %s", MODEL_PATH)
    return _model, _meta


def encode_crop_type(crop_type: str | None) -> int:
    """Map crop type string to integer label."""
    if not crop_type:
        return 4  # 'other'
    mapping = {
        "wheat": 0, "corn": 1, "maize": 1,
        "soybean": 2, "soybeans": 2,
        "rice": 3,
    }
    return mapping.get(crop_type.lower(), 4)


def build_feature_vector(
    ndvi_observations: list[dict],   # [{"date": str, "ndvi_mean": float, "ndwi_mean": float}]
    weather_snapshots: list[dict],    # [{"date": str, "temp_max": f, "temp_min": f, "rainfall_mm": f, "eto_mm": f, "gdd": f}]
    soil: dict | None,                # {ph_h2o, organic_carbon_g_kg, clay_pct, ...}
    planting_date: date | None,
    crop_type: str | None,
    reference_date: date | None = None,
) -> np.ndarray | None:
    """
    Build the 11-feature vector for model inference.

    Returns None if there is insufficient data to make a prediction.
    """
    ref = reference_date or date.today()

    if not ndvi_observations:
        return None

    # Sort by date
    ndvi_obs = sorted(ndvi_observations, key=lambda x: x["date"])
    wx = sorted(weather_snapshots, key=lambda x: x["date"])

    # NDVI features: last 4 weeks
    four_weeks_ago = (ref.toordinal() - 28)
    recent_ndvi = [
        o["ndvi_mean"] for o in ndvi_obs
        if o.get("ndvi_mean") is not None
        and date.fromisoformat(o["date"]).toordinal() >= four_weeks_ago
    ]
    ndvi_mean_last4w = float(np.mean(recent_ndvi)) if recent_ndvi else None
    if ndvi_mean_last4w is None:
        # Fall back to all available NDVI
        all_ndvi = [o["ndvi_mean"] for o in ndvi_obs if o.get("ndvi_mean") is not None]
        ndvi_mean_last4w = float(np.mean(all_ndvi)) if all_ndvi else 0.4

    # NDVI trend slope (linear regression over all observations)
    ndvi_dates = [
        (date.fromisoformat(o["date"]).toordinal(), o["ndvi_mean"])
        for o in ndvi_obs if o.get("ndvi_mean") is not None
    ]
    if len(ndvi_dates) >= 2:
        xs = np.array([d[0] for d in ndvi_dates], dtype=float)
        ys = np.array([d[1] for d in ndvi_dates], dtype=float)
        xs -= xs.mean()
        ndvi_trend_slope = float(np.dot(xs, ys) / (np.dot(xs, xs) + 1e-9))
    else:
        ndvi_trend_slope = 0.0

    # NDWI mean
    ndwi_vals = [o["ndwi_mean"] for o in ndvi_obs if o.get("ndwi_mean") is not None]
    ndwi_mean = float(np.mean(ndwi_vals)) if ndwi_vals else 0.0

    # Weather: cumulative since planting (or from first available record)
    planting_ord = planting_date.toordinal() if planting_date else None
    wx_since_planting = [
        s for s in wx
        if planting_ord is None or date.fromisoformat(s["date"]).toordinal() >= planting_ord
    ]
    if not wx_since_planting:
        wx_since_planting = wx  # use whatever we have

    gdd_cumulative = sum(
        (s["gdd"] or 0) for s in wx_since_planting if not s.get("is_forecast", False)
    )
    rainfall_mm = sum(
        (s["rainfall_mm"] or 0) for s in wx_since_planting if not s.get("is_forecast", False)
    )
    eto_mm = sum(
        (s["eto_mm"] or 0) for s in wx_since_planting if not s.get("is_forecast", False)
    )

    # Days since planting
    if planting_date:
        days_since_planting = max(1, (ref - planting_date).days)
    else:
        days_since_planting = 120  # default mid-season

    # Soil features
    soil = soil or {}
    soil_ph = soil.get("ph_h2o") or 6.5
    soil_oc = soil.get("organic_carbon_g_kg") or 15.0
    soil_clay_pct = soil.get("clay_pct") or 30.0

    crop_encoded = encode_crop_type(crop_type)

    features = np.array([[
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
        crop_encoded,
    ]], dtype=np.float32)

    return features


def predict_yield(
    ndvi_observations: list[dict],
    weather_snapshots: list[dict],
    soil: dict | None,
    planting_date: date | None,
    crop_type: str | None,
) -> dict[str, float | None]:
    """
    Predict yield for a field. Returns:
      {"predicted_yield_t_ha": float, "confidence_low": float, "confidence_high": float,
       "features_json": dict}

    Returns None values if the model cannot make a prediction.
    """
    try:
        model, meta = _load_model()
    except FileNotFoundError as exc:
        logger.error("%s", exc)
        return {
            "predicted_yield_t_ha": None,
            "confidence_low": None,
            "confidence_high": None,
            "features_json": None,
        }

    features = build_feature_vector(
        ndvi_observations, weather_snapshots, soil, planting_date, crop_type
    )
    if features is None:
        return {
            "predicted_yield_t_ha": None,
            "confidence_low": None,
            "confidence_high": None,
            "features_json": None,
        }

    prediction = float(model.predict(features)[0])
    rmse = meta.get("rmse_t_ha", 0.5)
    multiplier = meta.get("confidence_multiplier", 1.645)
    margin = rmse * multiplier

    feature_names = meta.get("feature_names", [])
    features_dict = {
        name: float(features[0, i])
        for i, name in enumerate(feature_names)
    } if feature_names else {}

    return {
        "predicted_yield_t_ha": round(prediction, 3),
        "confidence_low": round(max(0.0, prediction - margin), 3),
        "confidence_high": round(prediction + margin, 3),
        "features_json": features_dict,
    }
