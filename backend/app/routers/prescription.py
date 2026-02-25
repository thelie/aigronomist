import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Field, Farm, Prescription, User
from app.tasks.prescription import generate_field_prescription

router = APIRouter(tags=["prescription"])


def _get_field_with_access(field_id: uuid.UUID, db: Session, user: User) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    farm = db.get(Farm, field.farm_id)
    if not farm or farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return field


class PrescriptionResponse(BaseModel):
    id: str
    field_id: str
    created_at: str
    content_md: str
    model_used: str | None
    prompt_tokens: int | None
    completion_tokens: int | None


class PrescriptionRefreshResponse(BaseModel):
    task_id: str
    status: str = "queued"


@router.get("/fields/{field_id}/prescriptions", response_model=list[PrescriptionResponse])
def get_prescriptions(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    prescriptions = (
        db.query(Prescription)
        .filter(Prescription.field_id == field_id)
        .order_by(Prescription.created_at.desc())
        .all()
    )
    return [
        PrescriptionResponse(
            id=str(p.id),
            field_id=str(field_id),
            created_at=p.created_at.isoformat(),
            content_md=p.content_md,
            model_used=p.model_used,
            prompt_tokens=p.prompt_tokens,
            completion_tokens=p.completion_tokens,
        )
        for p in prescriptions
    ]


@router.post("/fields/{field_id}/prescriptions/generate", response_model=PrescriptionRefreshResponse)
def trigger_prescription(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_field_with_access(field_id, db, current_user)
    task = generate_field_prescription.delay(str(field_id))
    return PrescriptionRefreshResponse(task_id=task.id)
