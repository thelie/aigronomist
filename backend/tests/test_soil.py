"""
Tests for the SoilGrids service and soil API endpoints.
HTTP calls are mocked with respx.
"""
from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import pytest
import respx
from httpx import Response

from app.models import SoilProfile
from app.services.soilgrids import (
    _estimate_field_capacity,
    _mean_value,
    fetch_soil_profile,
)

POLYGON = {
    "type": "Polygon",
    "coordinates": [[[30.5, 50.5], [30.51, 50.5], [30.51, 50.51], [30.5, 50.51], [30.5, 50.5]]],
}


# ---------- helpers ----------

def _register_and_login(client, email, org="Org", password="pass"):
    client.post("/auth/register", json={"org_name": org, "email": email, "password": password})
    res = client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _create_farm_and_field(client, token):
    farm = client.post("/farms", json={"name": "Soil Farm"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "Soil Field", "geojson": POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    ).json()
    return farm["id"], field["id"]


# ---------- Pure function tests ----------

def test_estimate_field_capacity_typical():
    """High clay → higher field capacity."""
    fc_high_clay = _estimate_field_capacity(clay_pct=40.0, sand_pct=20.0)
    fc_high_sand = _estimate_field_capacity(clay_pct=10.0, sand_pct=70.0)
    assert fc_high_clay is not None
    assert fc_high_sand is not None
    assert fc_high_clay > fc_high_sand


def test_estimate_field_capacity_none_inputs():
    assert _estimate_field_capacity(None, None) is None
    assert _estimate_field_capacity(30.0, None) is None


def _make_soilgrids_response(ph_raw=65, ocd_raw=120, clay_raw=250, sand_raw=450, silt_raw=300):
    """Build a minimal SoilGrids v2 response payload."""
    def layer(name, value):
        return {
            "name": name,
            "depths": [{"label": "0-30cm", "values": {"mean": value}}],
        }

    return {
        "properties": {
            "layers": [
                layer("phh2o", ph_raw),
                layer("ocd", ocd_raw),
                layer("clay", clay_raw),
                layer("sand", sand_raw),
                layer("silt", silt_raw),
            ]
        }
    }


def test_mean_value_found():
    layers = _make_soilgrids_response()["properties"]["layers"]
    val = _mean_value(layers, "phh2o")
    assert val == pytest.approx(65.0)


def test_mean_value_not_found():
    layers = _make_soilgrids_response()["properties"]["layers"]
    val = _mean_value(layers, "nonexistent")
    assert val is None


@respx.mock
def test_fetch_soil_profile_success():
    respx.get("https://rest.isric.org/soilgrids/v2.0/properties/query").mock(
        return_value=Response(200, json=_make_soilgrids_response())
    )
    result = fetch_soil_profile(50.505, 30.505)

    assert result["ph_h2o"] == pytest.approx(6.5)           # 65 / 10
    assert result["organic_carbon_g_kg"] == pytest.approx(12.0)  # 120 / 10
    assert result["clay_pct"] == pytest.approx(25.0)        # 250 / 10
    assert result["sand_pct"] == pytest.approx(45.0)        # 450 / 10
    assert result["silt_pct"] == pytest.approx(30.0)        # 300 / 10
    assert result["field_capacity_vol_pct"] is not None


@respx.mock
def test_fetch_soil_profile_api_error_returns_nones():
    respx.get("https://rest.isric.org/soilgrids/v2.0/properties/query").mock(
        return_value=Response(500, text="error")
    )
    result = fetch_soil_profile(50.505, 30.505)
    assert result["ph_h2o"] is None
    assert result["clay_pct"] is None


# ---------- API endpoint tests ----------

def test_soil_endpoint_not_found(client):
    token = _register_and_login(client, "soil1@test.com", "Soil Org 1")
    _, field_id = _create_farm_and_field(client, token)
    res = client.get(f"/fields/{field_id}/soil", headers=_auth(token))
    assert res.status_code == 404


def test_soil_endpoint_with_data(client, db):
    token = _register_and_login(client, "soil2@test.com", "Soil Org 2")
    _, field_id = _create_farm_and_field(client, token)

    profile = SoilProfile(
        field_id=uuid.UUID(field_id),
        ph_h2o=6.5,
        organic_carbon_g_kg=12.0,
        clay_pct=25.0,
        sand_pct=45.0,
        silt_pct=30.0,
        field_capacity_vol_pct=28.5,
    )
    db.add(profile)
    db.commit()

    res = client.get(f"/fields/{field_id}/soil", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["ph_h2o"] == pytest.approx(6.5)
    assert data["clay_pct"] == pytest.approx(25.0)
    assert data["field_id"] == field_id


def test_soil_endpoint_access_denied(client):
    token_a = _register_and_login(client, "soilA@test.com", "Soil Org A")
    token_b = _register_and_login(client, "soilB@test.com", "Soil Org B")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.get(f"/fields/{field_id}/soil", headers=_auth(token_b))
    assert res.status_code == 403


@patch("app.routers.soil.fetch_field_soil")
def test_trigger_soil_refresh(mock_task, client):
    token = _register_and_login(client, "soil3@test.com", "Soil Org 3")
    _, field_id = _create_farm_and_field(client, token)

    mock_task.delay.return_value = MagicMock(id="soil-task-id-789")

    res = client.post(f"/fields/{field_id}/soil/refresh", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "soil-task-id-789"
    assert data["status"] == "queued"
    mock_task.delay.assert_called_once_with(field_id)


# ---------- Celery task unit test ----------

@respx.mock
def test_fetch_field_soil_task_stores_profile(client, db):
    """Celery task fetches soil data and creates SoilProfile."""
    from app.tasks.soil import fetch_field_soil as task

    token = _register_and_login(client, "soil4@test.com", "Soil Org 4")
    _, field_id = _create_farm_and_field(client, token)

    respx.get("https://rest.isric.org/soilgrids/v2.0/properties/query").mock(
        return_value=Response(200, json=_make_soilgrids_response())
    )

    with patch("app.tasks.soil.SessionLocal", return_value=db):
        result = task(field_id)

    assert result["fetched"] is True

    profile = (
        db.query(SoilProfile)
        .filter(SoilProfile.field_id == uuid.UUID(field_id))
        .first()
    )
    assert profile is not None
    assert profile.ph_h2o == pytest.approx(6.5)


@patch("app.tasks.soil.fetch_soil_profile")
def test_fetch_field_soil_task_skips_no_geometry(mock_fetch, client, db):
    """Task skips soil fetch if field has no geometry."""
    from app.tasks.soil import fetch_field_soil as task

    token = _register_and_login(client, "soil5@test.com", "Soil Org 5")
    farm = client.post("/farms", json={"name": "F"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "No Geom"},
        headers=_auth(token),
    ).json()

    with patch("app.tasks.soil.SessionLocal", return_value=db):
        result = task(field["id"])

    assert result["fetched"] is False
    mock_fetch.assert_not_called()
