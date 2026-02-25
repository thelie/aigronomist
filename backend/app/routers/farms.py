import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Farm, User
from app.models.user import UserRole
from app.schemas.farm import FarmCreate, FarmUpdate, FarmRead

router = APIRouter(prefix="/farms", tags=["farms"])


def _get_farm_or_404(farm_id: uuid.UUID, db: Session) -> Farm:
    farm = db.get(Farm, farm_id)
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    return farm


def _check_farm_access(farm: Farm, user: User) -> None:
    """Farmers can only access their own org's farms; agronomists see all in org."""
    if farm.org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")


@router.get("", response_model=list[FarmRead])
def list_farms(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Farm).filter(Farm.org_id == current_user.org_id).all()


@router.post("", response_model=FarmRead, status_code=status.HTTP_201_CREATED)
def create_farm(
    body: FarmCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.agronomist:
        raise HTTPException(status_code=403, detail="Only agronomists can create farms")
    farm = Farm(name=body.name, org_id=current_user.org_id)
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return farm


@router.get("/{farm_id}", response_model=FarmRead)
def get_farm(
    farm_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = _get_farm_or_404(farm_id, db)
    _check_farm_access(farm, current_user)
    return farm


@router.put("/{farm_id}", response_model=FarmRead)
def update_farm(
    farm_id: uuid.UUID,
    body: FarmUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = _get_farm_or_404(farm_id, db)
    _check_farm_access(farm, current_user)
    if current_user.role != UserRole.agronomist:
        raise HTTPException(status_code=403, detail="Only agronomists can update farms")
    farm.name = body.name
    db.commit()
    db.refresh(farm)
    return farm


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_farm(
    farm_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = _get_farm_or_404(farm_id, db)
    _check_farm_access(farm, current_user)
    if current_user.role != UserRole.agronomist:
        raise HTTPException(status_code=403, detail="Only agronomists can delete farms")
    db.delete(farm)
    db.commit()
