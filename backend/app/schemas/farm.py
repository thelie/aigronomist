import uuid
from datetime import datetime

from pydantic import BaseModel


class FarmCreate(BaseModel):
    name: str


class FarmUpdate(BaseModel):
    name: str


class FarmRead(BaseModel):
    id: uuid.UUID
    name: str
    org_id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
