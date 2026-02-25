"""
Tests for the Claude prescription service and API endpoints.
The Anthropic API is mocked — no real API calls are made.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.models import Prescription
from app.services.prescription import (
    _compute_weather_summary,
    _format_field_context,
    generate_prescription,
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
    farm = client.post("/farms", json={"name": "Rx Farm"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "Rx Field", "geojson": POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    ).json()
    return farm["id"], field["id"]


def _sample_ndvi():
    return [
        {"date": "2026-04-01", "ndvi_mean": 0.45, "ndwi_mean": -0.1},
        {"date": "2026-05-01", "ndvi_mean": 0.78, "ndwi_mean": 0.0},
    ]


def _sample_weather():
    return [
        {"date": f"2026-04-{d:02d}", "rainfall_mm": 3.0, "eto_mm": 2.5,
         "gdd": 6.0, "is_forecast": False}
        for d in range(1, 11)
    ]


# ---------- Pure service function tests ----------

def test_compute_weather_summary_rainfall():
    """Weather summary correctly aggregates rainfall from last 30 days."""
    today_str = date.today().isoformat()
    wx = [
        {"date": today_str, "rainfall_mm": 5.0, "eto_mm": 2.0, "gdd": 8.0, "is_forecast": False},
    ]
    summary = _compute_weather_summary(wx)
    assert summary["rainfall_mm"] == pytest.approx(5.0)
    assert summary["water_balance_mm"] == pytest.approx(3.0)


def test_compute_weather_summary_forecast_excluded_from_history():
    """Forecast entries don't count towards historical rainfall."""
    from datetime import timedelta
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    wx = [
        {"date": tomorrow, "rainfall_mm": 10.0, "eto_mm": 2.0, "gdd": 5.0, "is_forecast": True},
    ]
    summary = _compute_weather_summary(wx)
    assert summary["rainfall_mm"] == pytest.approx(0.0)
    assert summary["forecast"]["rainfall_7d"] == pytest.approx(10.0)


def test_format_field_context_includes_key_sections():
    """Formatted context string includes field name, NDVI, weather, soil sections."""
    context = _format_field_context(
        field_name="North Block",
        crop_type="wheat",
        planting_date=date(2026, 3, 1),
        area_ha=12.5,
        ndvi_observations=_sample_ndvi(),
        weather_summary=_compute_weather_summary(_sample_weather()),
        soil={"ph_h2o": 6.5, "organic_carbon_g_kg": 15.0, "clay_pct": 25.0},
        yield_prediction={"predicted_yield_t_ha": 5.8, "confidence_low": 5.1, "confidence_high": 6.5},
    )
    assert "North Block" in context
    assert "wheat" in context.lower() or "Wheat" in context
    assert "NDVI" in context
    assert "rainfall" in context.lower()
    assert "pH" in context or "ph" in context.lower()
    assert "5.8" in context


# ---------- generate_prescription mocked test ----------

@patch("app.services.prescription.anthropic.Anthropic")
def test_generate_prescription_calls_claude(mock_anthropic_cls):
    """generate_prescription calls Claude API and returns structured result."""
    mock_client = MagicMock()
    mock_anthropic_cls.return_value = mock_client

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="## Summary\nField looks good.\n\n## Priority Actions\n1. Apply fertilizer.")]
    mock_response.usage.input_tokens = 500
    mock_response.usage.output_tokens = 120
    mock_client.messages.create.return_value = mock_response

    result = generate_prescription(
        field_name="Test Field",
        crop_type="corn",
        planting_date=date(2026, 3, 1),
        area_ha=10.0,
        ndvi_observations=_sample_ndvi(),
        weather_snapshots=_sample_weather(),
        soil={"ph_h2o": 6.5, "organic_carbon_g_kg": 15.0},
        yield_prediction={"predicted_yield_t_ha": 8.5, "confidence_low": 7.8, "confidence_high": 9.2},
    )

    mock_client.messages.create.assert_called_once()
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == "claude-sonnet-4-6"
    assert call_kwargs["max_tokens"] == 1024

    assert "Summary" in result["content_md"]
    assert result["model_used"] == "claude-sonnet-4-6"
    assert result["prompt_tokens"] == 500
    assert result["completion_tokens"] == 120


# ---------- API endpoint tests ----------

def test_prescriptions_empty(client):
    token = _register_and_login(client, "rx1@test.com", "Rx Org 1")
    _, field_id = _create_farm_and_field(client, token)
    res = client.get(f"/fields/{field_id}/prescriptions", headers=_auth(token))
    assert res.status_code == 200
    assert res.json() == []


def test_prescriptions_with_data(client, db):
    token = _register_and_login(client, "rx2@test.com", "Rx Org 2")
    _, field_id = _create_farm_and_field(client, token)

    p = Prescription(
        field_id=uuid.UUID(field_id),
        content_md="## Summary\nField is healthy.",
        model_used="claude-sonnet-4-6",
        prompt_tokens=400,
        completion_tokens=100,
    )
    db.add(p)
    db.commit()

    res = client.get(f"/fields/{field_id}/prescriptions", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert "healthy" in data[0]["content_md"]
    assert data[0]["model_used"] == "claude-sonnet-4-6"


def test_prescriptions_access_denied(client):
    token_a = _register_and_login(client, "rxA@test.com", "Rx Org A")
    token_b = _register_and_login(client, "rxB@test.com", "Rx Org B")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.get(f"/fields/{field_id}/prescriptions", headers=_auth(token_b))
    assert res.status_code == 403


@patch("app.routers.prescription.generate_field_prescription")
def test_trigger_prescription(mock_task, client):
    token = _register_and_login(client, "rx3@test.com", "Rx Org 3")
    _, field_id = _create_farm_and_field(client, token)

    mock_task.delay.return_value = MagicMock(id="rx-task-id-001")

    res = client.post(f"/fields/{field_id}/prescriptions/generate", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "rx-task-id-001"
    assert data["status"] == "queued"
    mock_task.delay.assert_called_once_with(field_id)


# ---------- Celery task unit test ----------

@patch("app.tasks.prescription.generate_prescription")
def test_generate_field_prescription_task(mock_generate, client, db):
    """Celery task calls generate_prescription and stores a Prescription row."""
    from app.tasks.prescription import generate_field_prescription

    mock_generate.return_value = {
        "content_md": "## Summary\nGood conditions.",
        "model_used": "claude-sonnet-4-6",
        "prompt_tokens": 350,
        "completion_tokens": 90,
    }

    token = _register_and_login(client, "rx4@test.com", "Rx Org 4")
    _, field_id = _create_farm_and_field(client, token)

    with patch("app.tasks.prescription.SessionLocal", return_value=db):
        result = generate_field_prescription(field_id)

    assert "prescription_id" in result

    prescriptions = (
        db.query(Prescription)
        .filter(Prescription.field_id == uuid.UUID(field_id))
        .all()
    )
    assert len(prescriptions) == 1
    assert "Good conditions" in prescriptions[0].content_md
    assert prescriptions[0].model_used == "claude-sonnet-4-6"
