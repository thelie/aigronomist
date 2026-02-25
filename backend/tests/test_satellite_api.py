"""
Tests for the satellite refresh/status/ndvi API endpoints.
Celery tasks are tested with task_always_eager=True (synchronous execution).
The Sentinel-2 fetch is mocked so no real network calls are made.
"""
from __future__ import annotations

import uuid
from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from app.models import SatelliteObservation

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
    farm = client.post("/farms", json={"name": "Test Farm"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "Test Field", "geojson": POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    ).json()
    return farm["id"], field["id"]


# ---------- NDVI timeseries endpoint ----------

def test_ndvi_timeseries_empty(client):
    token = _register_and_login(client, "sat1@test.com", "Sat Org 1")
    _, field_id = _create_farm_and_field(client, token)
    res = client.get(f"/fields/{field_id}/ndvi", headers=_auth(token))
    assert res.status_code == 200
    assert res.json() == []


def test_ndvi_timeseries_with_data(client, db):
    token = _register_and_login(client, "sat2@test.com", "Sat Org 2")
    _, field_id = _create_farm_and_field(client, token)

    # Insert a real observation
    obs = SatelliteObservation(
        field_id=uuid.UUID(field_id),
        date=date(2026, 3, 1),
        ndvi_mean=0.72,
        ndvi_std=0.05,
        ndwi_mean=-0.1,
        cloud_cover_pct=5.0,
    )
    db.add(obs)
    db.commit()

    res = client.get(f"/fields/{field_id}/ndvi", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["ndvi_mean"] == pytest.approx(0.72)
    assert data[0]["date"] == "2026-03-01"


def test_ndvi_timeseries_access_denied(client):
    token_a = _register_and_login(client, "satA@test.com", "Sat Org A")
    token_b = _register_and_login(client, "satB@test.com", "Sat Org B")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.get(f"/fields/{field_id}/ndvi", headers=_auth(token_b))
    assert res.status_code == 403


# ---------- Satellite refresh trigger ----------

@patch("app.routers.satellite.update_field_ndvi")
def test_trigger_satellite_refresh(mock_task, client):
    token = _register_and_login(client, "sat3@test.com", "Sat Org 3")
    _, field_id = _create_farm_and_field(client, token)

    mock_task.delay.return_value = MagicMock(id="mock-task-id-123")

    res = client.post(f"/fields/{field_id}/satellite/refresh", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "mock-task-id-123"
    assert data["status"] == "queued"
    mock_task.delay.assert_called_once_with(field_id)


@patch("app.routers.satellite.update_field_ndvi")
def test_trigger_satellite_refresh_access_denied(mock_task, client):
    token_a = _register_and_login(client, "satC@test.com", "Sat Org C")
    token_b = _register_and_login(client, "satD@test.com", "Sat Org D")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.post(f"/fields/{field_id}/satellite/refresh", headers=_auth(token_b))
    assert res.status_code == 403
    mock_task.delay.assert_not_called()


# ---------- Task status endpoint ----------

@patch("app.routers.satellite.AsyncResult")
def test_task_status_pending(mock_async_result, client):
    token = _register_and_login(client, "sat4@test.com", "Sat Org 4")
    _, field_id = _create_farm_and_field(client, token)

    mock_result = MagicMock()
    mock_result.status = "PENDING"
    mock_result.successful.return_value = False
    mock_result.failed.return_value = False
    mock_async_result.return_value = mock_result

    res = client.get(
        f"/fields/{field_id}/satellite/refresh/test-task-id",
        headers=_auth(token),
    )
    assert res.status_code == 200
    assert res.json()["status"] == "pending"
    assert res.json()["result"] is None


@patch("app.routers.satellite.AsyncResult")
def test_task_status_success(mock_async_result, client):
    token = _register_and_login(client, "sat5@test.com", "Sat Org 5")
    _, field_id = _create_farm_and_field(client, token)

    mock_result = MagicMock()
    mock_result.status = "SUCCESS"
    mock_result.successful.return_value = True
    mock_result.failed.return_value = False
    mock_result.result = {"field_id": field_id, "new_observations": 3}
    mock_async_result.return_value = mock_result

    res = client.get(
        f"/fields/{field_id}/satellite/refresh/done-task-id",
        headers=_auth(token),
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["result"]["new_observations"] == 3


@patch("app.routers.satellite.AsyncResult")
def test_task_status_failure(mock_async_result, client):
    token = _register_and_login(client, "sat6@test.com", "Sat Org 6")
    _, field_id = _create_farm_and_field(client, token)

    mock_result = MagicMock()
    mock_result.status = "FAILURE"
    mock_result.successful.return_value = False
    mock_result.failed.return_value = True
    mock_result.result = Exception("Network timeout")
    mock_async_result.return_value = mock_result

    res = client.get(
        f"/fields/{field_id}/satellite/refresh/failed-task-id",
        headers=_auth(token),
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "failure"
    assert "timeout" in data["error"].lower()


# ---------- Celery task unit test (no real Celery broker) ----------

@patch("app.tasks.satellite.search_sentinel2")
@patch("app.tasks.satellite.compute_ndvi_for_field")
@patch("app.tasks.satellite.compute_ndwi_for_field")
def test_update_field_ndvi_task_stores_observations(
    mock_ndwi, mock_ndvi, mock_search, client, db
):
    """The Celery task stores SatelliteObservation rows when given mock STAC items."""
    from datetime import datetime as dt
    from app.tasks.satellite import update_field_ndvi

    token = _register_and_login(client, "sat7@test.com", "Sat Org 7")
    _, field_id = _create_farm_and_field(client, token)

    # Build a mock STAC item
    mock_item = MagicMock()
    mock_item.datetime = dt(2026, 3, 15, 10, 0, 0)
    mock_item.properties = {"eo:cloud_cover": 8.0}
    mock_search.return_value = [mock_item]

    mock_ndvi.return_value = {"ndvi_mean": 0.68, "ndvi_std": 0.04}
    mock_ndwi.return_value = {"ndwi_mean": -0.12}

    # Patch SessionLocal to use the test DB session
    with patch("app.tasks.satellite.SessionLocal", return_value=db):
        result = update_field_ndvi(field_id)

    assert result["new_observations"] == 1

    obs = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.field_id == uuid.UUID(field_id))
        .all()
    )
    assert len(obs) == 1
    assert obs[0].ndvi_mean == pytest.approx(0.68)
    assert obs[0].cloud_cover_pct == pytest.approx(8.0)


@patch("app.tasks.satellite.search_sentinel2")
def test_update_field_ndvi_task_skips_no_geometry(mock_search, client, db):
    """Task returns 0 observations if field has no geometry."""
    from app.tasks.satellite import update_field_ndvi

    token = _register_and_login(client, "sat8@test.com", "Sat Org 8")
    farm = client.post("/farms", json={"name": "F"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "No Geom"},  # no geojson
        headers=_auth(token),
    ).json()

    with patch("app.tasks.satellite.SessionLocal", return_value=db):
        result = update_field_ndvi(field["id"])

    assert result["new_observations"] == 0
    mock_search.assert_not_called()
