"""
Celery task: update weather snapshots for a single field.
"""
from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

from app.celery_app import celery
from app.db import SessionLocal
from app.models import Field, WeatherSnapshot
from app.services.weather import centroid_from_wkt, fetch_weather

logger = logging.getLogger(__name__)


@celery.task(bind=True, name="weather.update_field_weather")
def update_field_weather(self, field_id: str) -> dict:
    """
    Fetch Open-Meteo weather for a field and upsert WeatherSnapshot rows.

    Date range: from last stored observation (or 30 days ago) to today + 16 days (forecast).
    Returns {"field_id": ..., "new_observations": int, "updated_observations": int}.
    """
    db = SessionLocal()
    try:
        field = db.get(Field, uuid.UUID(field_id))
        if not field:
            raise ValueError(f"Field {field_id} not found")

        if not field.geometry_wkt:
            logger.info("Field %s has no geometry; skipping weather update", field_id)
            return {"field_id": field_id, "new_observations": 0, "updated_observations": 0}

        lat, lon = centroid_from_wkt(field.geometry_wkt)

        # Date range: last stored observation → today + 16 days (forecast window)
        latest = (
            db.query(WeatherSnapshot)
            .filter(WeatherSnapshot.field_id == field.id)
            .order_by(WeatherSnapshot.date.desc())
            .first()
        )
        date_from = (
            (latest.date + timedelta(days=1)) if latest else (date.today() - timedelta(days=30))
        )
        date_to = date.today() + timedelta(days=16)

        weather_rows = fetch_weather(lat, lon, date_from, date_to)
        logger.info(
            "Fetched %d weather records for field %s", len(weather_rows), field_id
        )

        new_count = 0
        updated_count = 0
        for row in weather_rows:
            row_date = date.fromisoformat(row["date"])
            existing = (
                db.query(WeatherSnapshot)
                .filter(
                    WeatherSnapshot.field_id == field.id,
                    WeatherSnapshot.date == row_date,
                )
                .first()
            )

            if existing:
                # Update forecast rows (they may have been revised)
                existing.temp_max = row["temp_max"]
                existing.temp_min = row["temp_min"]
                existing.rainfall_mm = row["rainfall_mm"]
                existing.eto_mm = row["eto_mm"]
                existing.forecast_json = {
                    "gdd": row["gdd"],
                    "is_forecast": row["is_forecast"],
                }
                updated_count += 1
            else:
                snap = WeatherSnapshot(
                    field_id=field.id,
                    date=row_date,
                    temp_max=row["temp_max"],
                    temp_min=row["temp_min"],
                    rainfall_mm=row["rainfall_mm"],
                    eto_mm=row["eto_mm"],
                    forecast_json={
                        "gdd": row["gdd"],
                        "is_forecast": row["is_forecast"],
                    },
                )
                db.add(snap)
                new_count += 1

        db.commit()
        logger.info(
            "Weather update for field %s: %d new, %d updated",
            field_id, new_count, updated_count,
        )
        return {
            "field_id": field_id,
            "new_observations": new_count,
            "updated_observations": updated_count,
        }

    except Exception as exc:
        db.rollback()
        logger.exception("Error updating weather for field %s", field_id)
        raise self.retry(exc=exc, max_retries=2, countdown=60)
    finally:
        db.close()
