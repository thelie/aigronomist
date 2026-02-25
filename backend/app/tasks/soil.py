"""
Celery task: fetch and store soil profile for a field.
"""
from __future__ import annotations

import logging
import uuid

from app.celery_app import celery
from app.db import SessionLocal
from app.models import Field, SoilProfile
from app.services.soilgrids import fetch_soil_profile
from app.services.weather import centroid_from_wkt

logger = logging.getLogger(__name__)


@celery.task(bind=True, name="soil.fetch_field_soil")
def fetch_field_soil(self, field_id: str) -> dict:
    """
    Fetch SoilGrids data for a field's centroid and store as a SoilProfile.
    If a profile already exists, update it.
    Returns {"field_id": ..., "fetched": bool}.
    """
    db = SessionLocal()
    try:
        field = db.get(Field, uuid.UUID(field_id))
        if not field:
            raise ValueError(f"Field {field_id} not found")

        if not field.geometry_wkt:
            logger.info("Field %s has no geometry; skipping soil fetch", field_id)
            return {"field_id": field_id, "fetched": False}

        lat, lon = centroid_from_wkt(field.geometry_wkt)
        soil_data = fetch_soil_profile(lat, lon)

        existing = (
            db.query(SoilProfile)
            .filter(SoilProfile.field_id == field.id)
            .first()
        )

        if existing:
            for key, value in soil_data.items():
                setattr(existing, key, value)
        else:
            profile = SoilProfile(field_id=field.id, **soil_data)
            db.add(profile)

        db.commit()
        logger.info("Stored soil profile for field %s", field_id)
        return {"field_id": field_id, "fetched": True}

    except Exception as exc:
        db.rollback()
        logger.exception("Error fetching soil for field %s", field_id)
        raise self.retry(exc=exc, max_retries=2, countdown=30)
    finally:
        db.close()
