import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Field, Farm, YieldPrediction, User
from app.tasks.prediction import run_field_prediction

router = APIRouter(tags=["prediction"])


def _get_field_with_access(field_id: uuid.UUID, db: Session, user: User) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    farm = db.get(Farm, field.farm_id)
    if not farm or farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return field


class PredictionResponse(BaseModel):
    id: str
    field_id: str
    predicted_at: str
    predicted_yield_t_ha: float | None
    confidence_low: float | None
    confidence_high: float | None
    features_json: dict[str, Any] | None


class PredictionRefreshResponse(BaseModel):
    task_id: str
    status: str = "queued"


@router.get("/fields/{field_id}/prediction", response_model=list[PredictionResponse])
def get_predictions(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    predictions = (
        db.query(YieldPrediction)
        .filter(YieldPrediction.field_id == field_id)
        .order_by(YieldPrediction.predicted_at.desc())
        .all()
    )
    return [
        PredictionResponse(
            id=str(p.id),
            field_id=str(field_id),
            predicted_at=p.predicted_at.isoformat(),
            predicted_yield_t_ha=p.predicted_yield_t_ha,
            confidence_low=p.confidence_low,
            confidence_high=p.confidence_high,
            features_json=p.features_json,
        )
        for p in predictions
    ]


@router.post("/fields/{field_id}/prediction/run", response_model=PredictionRefreshResponse)
def trigger_prediction(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    task = run_field_prediction.delay(str(field_id))
    return PredictionRefreshResponse(task_id=task.id)
