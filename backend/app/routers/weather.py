import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Field, Farm, WeatherSnapshot, User
from app.tasks.weather import update_field_weather

router = APIRouter(tags=["weather"])


def _get_field_with_access(field_id: uuid.UUID, db: Session, user: User) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    farm = db.get(Farm, field.farm_id)
    if not farm or farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return field


class WeatherEntry(BaseModel):
    date: str
    temp_max: float | None
    temp_min: float | None
    rainfall_mm: float | None
    eto_mm: float | None
    gdd: float | None
    is_forecast: bool


class WeatherRefreshResponse(BaseModel):
    task_id: str
    status: str = "queued"


@router.post("/fields/{field_id}/weather/refresh", response_model=WeatherRefreshResponse)
def trigger_weather_refresh(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    task = update_field_weather.delay(str(field_id))
    return WeatherRefreshResponse(task_id=task.id)


@router.get("/fields/{field_id}/weather", response_model=list[WeatherEntry])
def get_weather(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    snapshots = (
        db.query(WeatherSnapshot)
        .filter(WeatherSnapshot.field_id == field_id)
        .order_by(WeatherSnapshot.date.asc())
        .all()
    )
    return [
        WeatherEntry(
            date=str(snap.date),
            temp_max=snap.temp_max,
            temp_min=snap.temp_min,
            rainfall_mm=snap.rainfall_mm,
            eto_mm=snap.eto_mm,
            gdd=(snap.forecast_json or {}).get("gdd"),
            is_forecast=(snap.forecast_json or {}).get("is_forecast", False),
        )
        for snap in snapshots
    ]
