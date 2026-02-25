"""
Celery task: generate an agronomic prescription for a field using Claude API.
"""
from __future__ import annotations

import logging
import uuid

from app.celery_app import celery
from app.db import SessionLocal
from app.models import (
    Field, SatelliteObservation, WeatherSnapshot,
    SoilProfile, YieldPrediction, Prescription,
)
from app.services.prescription import generate_prescription

logger = logging.getLogger(__name__)


@celery.task(bind=True, name="prescription.generate_field_prescription")
def generate_field_prescription(self, field_id: str) -> dict:
    """
    Generate a prescription for a field using the latest available data.
    Stores a Prescription row.
    Returns {"field_id": ..., "prescription_id": str}.
    """
    db = SessionLocal()
    try:
        field = db.get(Field, uuid.UUID(field_id))
        if not field:
            raise ValueError(f"Field {field_id} not found")

        # NDVI observations
        ndvi_obs = (
            db.query(SatelliteObservation)
            .filter(SatelliteObservation.field_id == field.id)
            .order_by(SatelliteObservation.date.asc())
            .all()
        )
        ndvi_data = [
            {"date": str(o.date), "ndvi_mean": o.ndvi_mean, "ndwi_mean": o.ndwi_mean}
            for o in ndvi_obs
        ]

        # Weather snapshots
        wx_snaps = (
            db.query(WeatherSnapshot)
            .filter(WeatherSnapshot.field_id == field.id)
            .order_by(WeatherSnapshot.date.asc())
            .all()
        )
        wx_data = [
            {
                "date": str(s.date),
                "rainfall_mm": s.rainfall_mm,
                "eto_mm": s.eto_mm,
                "gdd": (s.forecast_json or {}).get("gdd"),
                "is_forecast": (s.forecast_json or {}).get("is_forecast", False),
            }
            for s in wx_snaps
        ]

        # Soil profile
        soil_profile = (
            db.query(SoilProfile).filter(SoilProfile.field_id == field.id).first()
        )
        soil_data = None
        if soil_profile:
            soil_data = {
                "ph_h2o": soil_profile.ph_h2o,
                "organic_carbon_g_kg": soil_profile.organic_carbon_g_kg,
                "clay_pct": soil_profile.clay_pct,
                "field_capacity_vol_pct": soil_profile.field_capacity_vol_pct,
            }

        # Latest yield prediction
        latest_pred = (
            db.query(YieldPrediction)
            .filter(YieldPrediction.field_id == field.id)
            .order_by(YieldPrediction.predicted_at.desc())
            .first()
        )
        pred_data = None
        if latest_pred:
            pred_data = {
                "predicted_yield_t_ha": latest_pred.predicted_yield_t_ha,
                "confidence_low": latest_pred.confidence_low,
                "confidence_high": latest_pred.confidence_high,
            }

        result = generate_prescription(
            field_name=field.name,
            crop_type=field.crop_type,
            planting_date=field.planting_date,
            area_ha=field.area_ha,
            ndvi_observations=ndvi_data,
            weather_snapshots=wx_data,
            soil=soil_data,
            yield_prediction=pred_data,
        )

        prescription = Prescription(
            field_id=field.id,
            content_md=result["content_md"],
            model_used=result["model_used"],
            prompt_tokens=result["prompt_tokens"],
            completion_tokens=result["completion_tokens"],
        )
        db.add(prescription)
        db.commit()
        db.refresh(prescription)

        logger.info("Generated prescription %s for field %s", prescription.id, field_id)
        return {"field_id": field_id, "prescription_id": str(prescription.id)}

    except Exception as exc:
        db.rollback()
        logger.exception("Error generating prescription for field %s", field_id)
        raise self.retry(exc=exc, max_retries=1, countdown=30)
    finally:
        db.close()
