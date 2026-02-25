"""
Celery task: run yield prediction for a field and store result.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.celery_app import celery
from app.db import SessionLocal
from app.models import Field, SatelliteObservation, WeatherSnapshot, SoilProfile, YieldPrediction
from app.services.prediction import predict_yield

logger = logging.getLogger(__name__)


@celery.task(bind=True, name="prediction.run_field_prediction")
def run_field_prediction(self, field_id: str) -> dict:
    """
    Run yield prediction for a field and store YieldPrediction row.
    Returns {"field_id": ..., "predicted_yield_t_ha": float | None}.
    """
    db = SessionLocal()
    try:
        field = db.get(Field, uuid.UUID(field_id))
        if not field:
            raise ValueError(f"Field {field_id} not found")

        # Gather NDVI observations
        ndvi_obs = (
            db.query(SatelliteObservation)
            .filter(SatelliteObservation.field_id == field.id)
            .order_by(SatelliteObservation.date.asc())
            .all()
        )
        ndvi_data = [
            {
                "date": str(o.date),
                "ndvi_mean": o.ndvi_mean,
                "ndwi_mean": o.ndwi_mean,
            }
            for o in ndvi_obs
        ]

        # Gather weather snapshots (historical only)
        wx_snaps = (
            db.query(WeatherSnapshot)
            .filter(WeatherSnapshot.field_id == field.id)
            .order_by(WeatherSnapshot.date.asc())
            .all()
        )
        wx_data = [
            {
                "date": str(s.date),
                "temp_max": s.temp_max,
                "temp_min": s.temp_min,
                "rainfall_mm": s.rainfall_mm,
                "eto_mm": s.eto_mm,
                "gdd": (s.forecast_json or {}).get("gdd"),
                "is_forecast": (s.forecast_json or {}).get("is_forecast", False),
            }
            for s in wx_snaps
        ]

        # Gather soil profile
        soil_profile = (
            db.query(SoilProfile)
            .filter(SoilProfile.field_id == field.id)
            .first()
        )
        soil_data = None
        if soil_profile:
            soil_data = {
                "ph_h2o": soil_profile.ph_h2o,
                "organic_carbon_g_kg": soil_profile.organic_carbon_g_kg,
                "clay_pct": soil_profile.clay_pct,
            }

        result = predict_yield(
            ndvi_observations=ndvi_data,
            weather_snapshots=wx_data,
            soil=soil_data,
            planting_date=field.planting_date,
            crop_type=field.crop_type,
        )

        pred = YieldPrediction(
            field_id=field.id,
            predicted_at=datetime.now(timezone.utc),
            predicted_yield_t_ha=result["predicted_yield_t_ha"],
            confidence_low=result["confidence_low"],
            confidence_high=result["confidence_high"],
            features_json=result["features_json"],
        )
        db.add(pred)
        db.commit()

        logger.info(
            "Yield prediction for field %s: %.2f t/ha",
            field_id,
            result["predicted_yield_t_ha"] or 0,
        )
        return {
            "field_id": field_id,
            "predicted_yield_t_ha": result["predicted_yield_t_ha"],
        }

    except Exception as exc:
        db.rollback()
        logger.exception("Error running prediction for field %s", field_id)
        raise self.retry(exc=exc, max_retries=2, countdown=30)
    finally:
        db.close()
