"""
Tests for the Open-Meteo weather service and weather API endpoints.
HTTP calls are mocked with respx; no real network calls are made.
"""
from __future__ import annotations

import uuid
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
import respx
from httpx import Response

from app.services.weather import centroid_from_wkt, compute_gdd, fetch_weather
from app.models import WeatherSnapshot

POLYGON = {
    "type": "Polygon",
    "coordinates": [[[30.5, 50.5], [30.51, 50.5], [30.51, 50.51], [30.5, 50.51], [30.5, 50.5]]],
}

SAMPLE_WKT = (
    "POLYGON ((30.5 50.5, 30.51 50.5, 30.51 50.51, 30.5 50.51, 30.5 50.5))"
)


# ---------- helpers ----------

def _register_and_login(client, email, org="Org", password="pass"):
    client.post("/auth/register", json={"org_name": org, "email": email, "password": password})
    res = client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _create_farm_and_field(client, token):
    farm = client.post("/farms", json={"name": "Weather Farm"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "Weather Field", "geojson": POLYGON, "crop_type": "corn"},
        headers=_auth(token),
    ).json()
    return farm["id"], field["id"]


# ---------- Pure function tests ----------

def test_compute_gdd_above_base():
    gdd = compute_gdd(25.0, 15.0, base_temp=10.0)
    assert abs(gdd - 10.0) < 1e-5


def test_compute_gdd_below_base():
    gdd = compute_gdd(8.0, 2.0, base_temp=10.0)
    assert gdd == 0.0


def test_compute_gdd_at_base():
    gdd = compute_gdd(10.0, 10.0, base_temp=10.0)
    assert gdd == 0.0


def test_centroid_from_wkt():
    lat, lon = centroid_from_wkt(SAMPLE_WKT)
    assert abs(lat - 50.505) < 0.001
    assert abs(lon - 30.505) < 0.001


# ---------- fetch_weather mocked ----------

def _make_open_meteo_response(start_date: str, num_days: int = 3):
    """Build a minimal Open-Meteo daily response payload."""
    from datetime import date, timedelta
    dates = [
        (date.fromisoformat(start_date) + timedelta(days=i)).isoformat()
        for i in range(num_days)
    ]
    return {
        "daily": {
            "time": dates,
            "temperature_2m_max": [20.0 + i for i in range(num_days)],
            "temperature_2m_min": [10.0 + i for i in range(num_days)],
            "precipitation_sum": [1.5 * i for i in range(num_days)],
            "et0_fao_evapotranspiration": [2.0 + 0.1 * i for i in range(num_days)],
        }
    }


@respx.mock
def test_fetch_weather_historical():
    """fetch_weather returns correct records for a past date range."""
    respx.get("https://archive-api.open-meteo.com/v1/archive").mock(
        return_value=Response(200, json=_make_open_meteo_response("2026-01-01", 3))
    )
    rows = fetch_weather(50.505, 30.505, date(2026, 1, 1), date(2026, 1, 3))

    assert len(rows) == 3
    assert rows[0]["date"] == "2026-01-01"
    assert rows[0]["temp_max"] == pytest.approx(20.0)
    assert rows[0]["temp_min"] == pytest.approx(10.0)
    assert rows[0]["gdd"] == pytest.approx(5.0)  # (20+10)/2 - 10 = 5
    assert rows[0]["is_forecast"] is False


@respx.mock
def test_fetch_weather_forecast():
    """fetch_weather uses forecast API for future dates."""
    from datetime import date as dt
    import datetime
    future_start = (dt.today() + datetime.timedelta(days=1)).isoformat()

    respx.get("https://api.open-meteo.com/v1/forecast").mock(
        return_value=Response(200, json=_make_open_meteo_response(future_start, 2))
    )

    future_date = dt.fromisoformat(future_start)
    rows = fetch_weather(50.505, 30.505, future_date, future_date)
    assert len(rows) >= 1
    assert rows[0]["is_forecast"] is True


@respx.mock
def test_fetch_weather_api_error_returns_empty():
    """fetch_weather returns [] on HTTP error."""
    respx.get("https://archive-api.open-meteo.com/v1/archive").mock(
        return_value=Response(500, text="Server error")
    )
    rows = fetch_weather(50.505, 30.505, date(2026, 1, 1), date(2026, 1, 3))
    assert rows == []


# ---------- API endpoint tests ----------

def test_weather_endpoint_empty(client):
    token = _register_and_login(client, "wx1@test.com", "WX Org 1")
    _, field_id = _create_farm_and_field(client, token)
    res = client.get(f"/fields/{field_id}/weather", headers=_auth(token))
    assert res.status_code == 200
    assert res.json() == []


def test_weather_endpoint_with_data(client, db):
    token = _register_and_login(client, "wx2@test.com", "WX Org 2")
    _, field_id = _create_farm_and_field(client, token)

    snap = WeatherSnapshot(
        field_id=uuid.UUID(field_id),
        date=date(2026, 3, 1),
        temp_max=22.0,
        temp_min=12.0,
        rainfall_mm=3.5,
        eto_mm=2.1,
        forecast_json={"gdd": 7.0, "is_forecast": False},
    )
    db.add(snap)
    db.commit()

    res = client.get(f"/fields/{field_id}/weather", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["date"] == "2026-03-01"
    assert data[0]["temp_max"] == pytest.approx(22.0)
    assert data[0]["gdd"] == pytest.approx(7.0)
    assert data[0]["is_forecast"] is False


def test_weather_endpoint_access_denied(client):
    token_a = _register_and_login(client, "wxA@test.com", "WX Org A")
    token_b = _register_and_login(client, "wxB@test.com", "WX Org B")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.get(f"/fields/{field_id}/weather", headers=_auth(token_b))
    assert res.status_code == 403


@patch("app.routers.weather.update_field_weather")
def test_trigger_weather_refresh(mock_task, client):
    token = _register_and_login(client, "wx3@test.com", "WX Org 3")
    _, field_id = _create_farm_and_field(client, token)

    mock_task.delay.return_value = MagicMock(id="wx-task-id-456")

    res = client.post(f"/fields/{field_id}/weather/refresh", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "wx-task-id-456"
    assert data["status"] == "queued"
    mock_task.delay.assert_called_once_with(field_id)


@patch("app.routers.weather.update_field_weather")
def test_trigger_weather_refresh_access_denied(mock_task, client):
    token_a = _register_and_login(client, "wxC@test.com", "WX Org C")
    token_b = _register_and_login(client, "wxD@test.com", "WX Org D")
    _, field_id = _create_farm_and_field(client, token_a)

    res = client.post(f"/fields/{field_id}/weather/refresh", headers=_auth(token_b))
    assert res.status_code == 403
    mock_task.delay.assert_not_called()


# ---------- Celery task unit test ----------

@respx.mock
def test_update_field_weather_task_stores_snapshots(client, db):
    """Celery task fetches weather and stores WeatherSnapshot rows."""
    from app.tasks.weather import update_field_weather

    token = _register_and_login(client, "wx4@test.com", "WX Org 4")
    _, field_id = _create_farm_and_field(client, token)

    # Mock Open-Meteo archive response
    respx.get("https://archive-api.open-meteo.com/v1/archive").mock(
        return_value=Response(200, json=_make_open_meteo_response("2026-01-01", 2))
    )

    with patch("app.tasks.weather.SessionLocal", return_value=db):
        # Fix the date range to only query historical data
        with patch("app.tasks.weather.date") as mock_date:
            mock_date.today.return_value = date(2026, 2, 1)
            mock_date.fromisoformat = date.fromisoformat
            result = update_field_weather(field_id)

    assert result["new_observations"] == 2
    snaps = (
        db.query(WeatherSnapshot)
        .filter(WeatherSnapshot.field_id == uuid.UUID(field_id))
        .all()
    )
    assert len(snaps) == 2
    assert snaps[0].temp_max == pytest.approx(20.0)


@patch("app.tasks.weather.fetch_weather", return_value=[])
def test_update_field_weather_task_skips_no_geometry(mock_fetch, client, db):
    """Task skips fetch if field has no geometry."""
    from app.tasks.weather import update_field_weather

    token = _register_and_login(client, "wx5@test.com", "WX Org 5")
    farm = client.post("/farms", json={"name": "F"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "No Geom"},  # no geojson
        headers=_auth(token),
    ).json()

    with patch("app.tasks.weather.SessionLocal", return_value=db):
        result = update_field_weather(field["id"])

    assert result["new_observations"] == 0
    mock_fetch.assert_not_called()
