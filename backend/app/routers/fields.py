import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models import Farm, Field, User
from app.schemas.field import FieldCreate, FieldUpdate, FieldRead, FieldGeoJSON
from app.services.geometry import geojson_to_wkt, wkt_to_geojson, compute_area_ha
from app.tasks.soil import fetch_field_soil

router = APIRouter(tags=["fields"])


def _get_farm_or_404(farm_id: uuid.UUID, db: Session) -> Farm:
    farm = db.get(Farm, farm_id)
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    return farm


def _get_field_or_404(field_id: uuid.UUID, db: Session) -> Field:
    field = db.get(Field, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    return field


def _check_org_access(org_id: uuid.UUID, user: User) -> None:
    if org_id != user.org_id:
        raise HTTPException(status_code=403, detail="Access denied")


def _field_to_schema(field: Field) -> FieldRead:
    geojson = wkt_to_geojson(field.geometry_wkt) if field.geometry_wkt else None
    return FieldRead(
        id=field.id,
        name=field.name,
        farm_id=field.farm_id,
        area_ha=field.area_ha,
        crop_type=field.crop_type,
        planting_date=field.planting_date,
        created_at=field.created_at,
        geojson=geojson,
    )


# --- Fields under a farm ---

@router.get("/farms/{farm_id}/fields", response_model=list[FieldRead])
def list_fields(
    farm_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = _get_farm_or_404(farm_id, db)
    _check_org_access(farm.org_id, current_user)
    fields = db.query(Field).filter(Field.farm_id == farm_id).all()
    return [_field_to_schema(f) for f in fields]


@router.post("/farms/{farm_id}/fields", response_model=FieldRead, status_code=status.HTTP_201_CREATED)
def create_field(
    farm_id: uuid.UUID,
    body: FieldCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = _get_farm_or_404(farm_id, db)
    _check_org_access(farm.org_id, current_user)

    geometry_wkt = None
    area_ha = body.area_ha
    if body.geojson:
        geometry_wkt = geojson_to_wkt(body.geojson)
        if area_ha is None:
            area_ha = compute_area_ha(body.geojson)

    field = Field(
        name=body.name,
        farm_id=farm_id,
        geometry_wkt=geometry_wkt,
        area_ha=area_ha,
        crop_type=body.crop_type,
        planting_date=body.planting_date,
    )
    db.add(field)
    db.commit()
    db.refresh(field)

    # Kick off async soil fetch if the field has geometry
    if field.geometry_wkt:
        fetch_field_soil.delay(str(field.id))

    return _field_to_schema(field)


# --- Individual field operations ---

@router.get("/fields/{field_id}", response_model=FieldRead)
def get_field(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    field = _get_field_or_404(field_id, db)
    farm = _get_farm_or_404(field.farm_id, db)
    _check_org_access(farm.org_id, current_user)
    return _field_to_schema(field)


@router.put("/fields/{field_id}", response_model=FieldRead)
def update_field(
    field_id: uuid.UUID,
    body: FieldUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    field = _get_field_or_404(field_id, db)
    farm = _get_farm_or_404(field.farm_id, db)
    _check_org_access(farm.org_id, current_user)

    if body.name is not None:
        field.name = body.name
    if body.geojson is not None:
        field.geometry_wkt = geojson_to_wkt(body.geojson)
        if body.area_ha is None:
            field.area_ha = compute_area_ha(body.geojson)
    if body.area_ha is not None:
        field.area_ha = body.area_ha
    if body.crop_type is not None:
        field.crop_type = body.crop_type
    if body.planting_date is not None:
        field.planting_date = body.planting_date

    db.commit()
    db.refresh(field)
    return _field_to_schema(field)


@router.delete("/fields/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_field(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    field = _get_field_or_404(field_id, db)
    farm = _get_farm_or_404(field.farm_id, db)
    _check_org_access(farm.org_id, current_user)
    db.delete(field)
    db.commit()


@router.get("/fields/{field_id}/geojson", response_model=FieldGeoJSON)
def get_field_geojson(
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    field = _get_field_or_404(field_id, db)
    farm = _get_farm_or_404(field.farm_id, db)
    _check_org_access(farm.org_id, current_user)

    geometry = wkt_to_geojson(field.geometry_wkt) if field.geometry_wkt else None
    return FieldGeoJSON(
        id=str(field.id),
        geometry=geometry,
        properties={
            "name": field.name,
            "crop_type": field.crop_type,
            "planting_date": str(field.planting_date) if field.planting_date else None,
            "area_ha": field.area_ha,
        },
    )
