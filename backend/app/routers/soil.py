import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Field, Farm, SoilProfile, User
from app.tasks.soil import fetch_field_soil

router = APIRouter(tags=["soil"])


def _get_field_with_access(field_id: uuid.UUID, db: Session, user: User) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    farm = db.get(Farm, field.farm_id)
    if not farm or farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return field


class SoilProfileResponse(BaseModel):
    field_id: str
    ph_h2o: float | None
    organic_carbon_g_kg: float | None
    clay_pct: float | None
    sand_pct: float | None
    silt_pct: float | None
    field_capacity_vol_pct: float | None


class SoilRefreshResponse(BaseModel):
    task_id: str
    status: str = "queued"


@router.get("/fields/{field_id}/soil", response_model=SoilProfileResponse)
def get_soil_profile(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    field = _get_field_with_access(field_id, db, current_user)
    profile = (
        db.query(SoilProfile).filter(SoilProfile.field_id == field.id).first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Soil profile not yet available")

    return SoilProfileResponse(
        field_id=str(field_id),
        ph_h2o=profile.ph_h2o,
        organic_carbon_g_kg=profile.organic_carbon_g_kg,
        clay_pct=profile.clay_pct,
        sand_pct=profile.sand_pct,
        silt_pct=profile.silt_pct,
        field_capacity_vol_pct=profile.field_capacity_vol_pct,
    )


@router.post("/fields/{field_id}/soil/refresh", response_model=SoilRefreshResponse)
def trigger_soil_refresh(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    task = fetch_field_soil.delay(str(field_id))
    return SoilRefreshResponse(task_id=task.id)
