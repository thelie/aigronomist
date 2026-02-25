import uuid
from datetime import datetime, date
from typing import Any

from pydantic import BaseModel


class FieldCreate(BaseModel):
    name: str
    geojson: dict[str, Any] | None = None  # GeoJSON Polygon geometry
    area_ha: float | None = None
    crop_type: str | None = None
    planting_date: date | None = None


class FieldUpdate(BaseModel):
    name: str | None = None
    geojson: dict[str, Any] | None = None
    area_ha: float | None = None
    crop_type: str | None = None
    planting_date: date | None = None


class FieldRead(BaseModel):
    id: uuid.UUID
    name: str
    farm_id: uuid.UUID
    area_ha: float | None
    crop_type: str | None
    planting_date: date | None
    created_at: datetime
    geojson: dict[str, Any] | None = None  # populated from geometry_wkt

    model_config = {"from_attributes": True}


class FieldGeoJSON(BaseModel):
    """Single GeoJSON Feature for a field."""
    type: str = "Feature"
    id: str
    geometry: dict[str, Any] | None
    properties: dict[str, Any]
