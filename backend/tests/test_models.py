"""Tests for SQLAlchemy model definitions (import + metadata verification)."""
import uuid
from datetime import date

import pytest

from app.models import (
    Organization,
    User,
    Farm,
    Field,
    SatelliteObservation,
    WeatherSnapshot,
    YieldPrediction,
    Prescription,
)
from app.db import Base


def test_all_models_importable():
    """All models can be imported without errors."""
    assert Organization.__tablename__ == "organizations"
    assert User.__tablename__ == "users"
    assert Farm.__tablename__ == "farms"
    assert Field.__tablename__ == "fields"
    assert SatelliteObservation.__tablename__ == "satellite_observations"
    assert WeatherSnapshot.__tablename__ == "weather_snapshots"
    assert YieldPrediction.__tablename__ == "yield_predictions"
    assert Prescription.__tablename__ == "prescriptions"


def test_all_tables_in_metadata():
    """All expected tables are present in SQLAlchemy metadata."""
    table_names = set(Base.metadata.tables.keys())
    expected = {
        "organizations",
        "users",
        "farms",
        "fields",
        "satellite_observations",
        "weather_snapshots",
        "yield_predictions",
        "prescriptions",
    }
    assert expected.issubset(table_names)


def test_organization_columns():
    table = Base.metadata.tables["organizations"]
    col_names = {c.name for c in table.columns}
    assert {"id", "name", "created_at"}.issubset(col_names)


def test_user_columns():
    table = Base.metadata.tables["users"]
    col_names = {c.name for c in table.columns}
    assert {"id", "email", "hashed_password", "role", "org_id", "created_at"}.issubset(col_names)


def test_field_columns():
    table = Base.metadata.tables["fields"]
    col_names = {c.name for c in table.columns}
    assert {"id", "name", "farm_id", "geometry_wkt", "area_ha", "crop_type", "planting_date"}.issubset(col_names)


def test_satellite_observation_columns():
    table = Base.metadata.tables["satellite_observations"]
    col_names = {c.name for c in table.columns}
    assert {"id", "field_id", "date", "ndvi_mean", "ndvi_std", "ndwi_mean", "cloud_cover_pct"}.issubset(col_names)


def test_yield_prediction_columns():
    table = Base.metadata.tables["yield_predictions"]
    col_names = {c.name for c in table.columns}
    assert {"id", "field_id", "predicted_at", "predicted_yield_t_ha", "confidence_low", "confidence_high"}.issubset(col_names)


def test_prescription_columns():
    table = Base.metadata.tables["prescriptions"]
    col_names = {c.name for c in table.columns}
    assert {"id", "field_id", "created_at", "content_md", "model_used", "prompt_tokens", "completion_tokens"}.issubset(col_names)


def test_foreign_key_constraints():
    """Verify FK relationships are defined in metadata."""
    users_table = Base.metadata.tables["users"]
    fk_targets = {fk.target_fullname for col in users_table.columns for fk in col.foreign_keys}
    assert "organizations.id" in fk_targets

    fields_table = Base.metadata.tables["fields"]
    fk_targets = {fk.target_fullname for col in fields_table.columns for fk in col.foreign_keys}
    assert "farms.id" in fk_targets
