import uuid

from celery.result import AsyncResult
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Field, Farm, SatelliteObservation, User
from app.tasks.satellite import update_field_ndvi

router = APIRouter(tags=["satellite"])


def _get_field_with_access(field_id: uuid.UUID, db: Session, user: User) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    farm = db.get(Farm, field.farm_id)
    if not farm or farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return field


class RefreshResponse(BaseModel):
    task_id: str
    status: str = "queued"


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str  # pending | started | success | failure
    result: dict | None = None
    error: str | None = None


class NdviObservation(BaseModel):
    date: str
    ndvi_mean: float | None
    ndvi_std: float | None
    ndwi_mean: float | None
    cloud_cover_pct: float | None


@router.post("/fields/{field_id}/satellite/refresh", response_model=RefreshResponse)
def trigger_satellite_refresh(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    task = update_field_ndvi.delay(str(field_id))
    return RefreshResponse(task_id=task.id)


@router.get(
    "/fields/{field_id}/satellite/refresh/{task_id}",
    response_model=TaskStatusResponse,
)
def get_refresh_status(
    field_id: uuid.UUID,
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    result = AsyncResult(task_id)

    status = result.status.lower()  # pending, started, success, failure, retry
    task_result = None
    error = None

    if result.successful():
        task_result = result.result
    elif result.failed():
        error = str(result.result)

    return TaskStatusResponse(
        task_id=task_id,
        status=status,
        result=task_result,
        error=error,
    )


@router.get("/fields/{field_id}/ndvi", response_model=list[NdviObservation])
def get_ndvi_timeseries(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    observations = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.field_id == field_id)
        .order_by(SatelliteObservation.date.asc())
        .all()
    )
    return [
        NdviObservation(
            date=str(obs.date),
            ndvi_mean=obs.ndvi_mean,
            ndvi_std=obs.ndvi_std,
            ndwi_mean=obs.ndwi_mean,
            cloud_cover_pct=obs.cloud_cover_pct,
        )
        for obs in observations
    ]
