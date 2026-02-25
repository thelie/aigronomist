"""
Celery task: update NDVI/NDWI observations for a single field.
"""
from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

from app.celery_app import celery
from app.db import SessionLocal
from app.models import Field, SatelliteObservation
from app.services.sentinel import (
    bbox_from_wkt,
    compute_ndvi_for_field,
    compute_ndwi_for_field,
    search_sentinel2,
)

logger = logging.getLogger(__name__)


@celery.task(bind=True, name="satellite.update_field_ndvi")
def update_field_ndvi(self, field_id: str) -> dict:
    """
    Fetch Sentinel-2 NDVI/NDWI for a field and store as SatelliteObservation rows.

    Date range: from last stored observation (or 90 days ago) to today.
    Returns summary dict: {"field_id": ..., "new_observations": int}.
    """
    db = SessionLocal()
    try:
        field = db.get(Field, uuid.UUID(field_id))
        if not field:
            raise ValueError(f"Field {field_id} not found")

        if not field.geometry_wkt:
            logger.info("Field %s has no geometry; skipping satellite update", field_id)
            return {"field_id": field_id, "new_observations": 0}

        # Determine date range
        latest = (
            db.query(SatelliteObservation)
            .filter(SatelliteObservation.field_id == field.id)
            .order_by(SatelliteObservation.date.desc())
            .first()
        )
        date_from = (latest.date + timedelta(days=1)) if latest else (date.today() - timedelta(days=90))
        date_to = date.today()

        if date_from > date_to:
            return {"field_id": field_id, "new_observations": 0}

        bbox = bbox_from_wkt(field.geometry_wkt)
        items = search_sentinel2(bbox, date_from, date_to)
        logger.info("Found %d Sentinel-2 items for field %s", len(items), field_id)

        new_count = 0
        for item in items:
            item_date = item.datetime.date() if item.datetime else None
            if not item_date:
                continue

            # Skip if we already have an observation for this date
            existing = (
                db.query(SatelliteObservation)
                .filter(
                    SatelliteObservation.field_id == field.id,
                    SatelliteObservation.date == item_date,
                )
                .first()
            )
            if existing:
                continue

            cloud_cover = item.properties.get("eo:cloud_cover")

            ndvi_stats = compute_ndvi_for_field(field.geometry_wkt, item)
            ndwi_stats = compute_ndwi_for_field(field.geometry_wkt, item)

            obs = SatelliteObservation(
                field_id=field.id,
                date=item_date,
                ndvi_mean=ndvi_stats.get("ndvi_mean"),
                ndvi_std=ndvi_stats.get("ndvi_std"),
                ndwi_mean=ndwi_stats.get("ndwi_mean"),
                cloud_cover_pct=cloud_cover,
            )
            db.add(obs)
            new_count += 1

        db.commit()
        logger.info("Stored %d new observations for field %s", new_count, field_id)
        return {"field_id": field_id, "new_observations": new_count}

    except Exception as exc:
        db.rollback()
        logger.exception("Error updating NDVI for field %s", field_id)
        raise self.retry(exc=exc, max_retries=2, countdown=60)
    finally:
        db.close()
