"""
Tests for the XGBoost yield prediction service and API endpoints.
Model inference is tested both with the real model (integration) and mocked (unit).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.models import YieldPrediction, SatelliteObservation, WeatherSnapshot, SoilProfile
from app.services.prediction import (
    build_feature_vector,
    encode_crop_type,
    predict_yield,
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
    farm = client.post("/farms", json={"name": "Pred Farm"}, headers=_auth(token)).json()
    field = client.post(
        f"/farms/{farm['id']}/fields",
        json={"name": "Pred Field", "geojson": POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    ).json()
    return farm["id"], field["id"]


def _sample_ndvi():
    return [
        {"date": "2026-04-01", "ndvi_mean": 0.45, "ndwi_mean": -0.1},
        {"date": "2026-04-15", "ndvi_mean": 0.62, "ndwi_mean": -0.05},
        {"date": "2026-05-01", "ndvi_mean": 0.78, "ndwi_mean": 0.0},
    ]


def _sample_weather():
    return [
        {"date": f"2026-04-{d:02d}", "temp_max": 22.0, "temp_min": 10.0,
         "rainfall_mm": 3.0, "eto_mm": 2.5, "gdd": 6.0, "is_forecast": False}
        for d in range(1, 31)
    ]


def _sample_soil():
    return {"ph_h2o": 6.5, "organic_carbon_g_kg": 15.0, "clay_pct": 25.0}


# ---------- Pure service tests ----------

def test_encode_crop_type_known():
    assert encode_crop_type("wheat") == 0
    assert encode_crop_type("corn") == 1
    assert encode_crop_type("Corn") == 1
    assert encode_crop_type("soybean") == 2
    assert encode_crop_type("rice") == 3


def test_encode_crop_type_unknown():
    assert encode_crop_type("sunflower") == 4
    assert encode_crop_type(None) == 4


def test_build_feature_vector_returns_correct_shape():
    features = build_feature_vector(
        _sample_ndvi(), _sample_weather(), _sample_soil(),
        planting_date=date(2026, 3, 1), crop_type="wheat",
    )
    assert features is not None
    assert features.shape == (1, 11)


def test_build_feature_vector_empty_ndvi_returns_none():
    features = build_feature_vector(
        [], _sample_weather(), _sample_soil(),
        planting_date=date(2026, 3, 1), crop_type="wheat",
    )
    assert features is None


def test_build_feature_vector_ndwi_mean():
    features = build_feature_vector(
        _sample_ndvi(), [], None, planting_date=None, crop_type="wheat"
    )
    assert features is not None
    # NDWI mean of [-0.1, -0.05, 0.0] ≈ -0.05
    ndwi_mean = features[0, 2]
    assert abs(ndwi_mean - (-0.05)) < 0.01


def test_predict_yield_real_model():
    """Integration test: actual model inference returns reasonable values."""
    result = predict_yield(_sample_ndvi(), _sample_weather(), _sample_soil(),
                           planting_date=date(2026, 3, 1), crop_type="wheat")
    assert result["predicted_yield_t_ha"] is not None
    assert 0.5 <= result["predicted_yield_t_ha"] <= 20.0
    assert result["confidence_low"] < result["predicted_yield_t_ha"]
    assert result["confidence_high"] > result["predicted_yield_t_ha"]
    assert isinstance(result["features_json"], dict)


def test_predict_yield_no_ndvi():
    """predict_yield with empty NDVI returns None values."""
    result = predict_yield([], _sample_weather(), _sample_soil(),
                           planting_date=None, crop_type="wheat")
    assert result["predicted_yield_t_ha"] is None


# ---------- API endpoint tests ----------

def test_prediction_endpoint_empty(client):
    token = _register_and_login(client, "pred1@test.com", "Pred Org 1")
    _, field_id = _create_farm_and_field(client, token)
    res = client.get(f"/fields/{field_id}/prediction", headers=_auth(token))
    assert res.status_code == 200
    assert res.json() == []


def test_prediction_endpoint_with_data(client, db):
    token = _register_and_login(client, "pred2@test.com", "Pred Org 2")
    _, field_id = _create_farm_and_field(client, token)

    pred = YieldPrediction(
        field_id=uuid.UUID(field_id),
        predicted_at=datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc),
        predicted_yield_t_ha=6.2,
        confidence_low=5.5,
        confidence_high=6.9,
        features_json={"ndvi_mean_last4w": 0.72},
    )
    db.add(pred)
    db.commit()

    res = client.get(f"/fields/{field_id}/prediction", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["predicted_yield_t_ha"] == pytest.approx(6.2)
    assert data[0]["confidence_low"] == pytest.approx(5.5)


def test_prediction_endpoint_access_denied(client):
    token_a = _register_and_login(client, "predA@test.com", "Pred Org A")
    token_b = _register_and_login(client, "predB@test.com", "Pred Org B")
    _, field_id = _create_farm_and_field(client, token_a)
    res = client.get(f"/fields/{field_id}/prediction", headers=_auth(token_b))
    assert res.status_code == 403


@patch("app.routers.prediction.run_field_prediction")
def test_trigger_prediction(mock_task, client):
    token = _register_and_login(client, "pred3@test.com", "Pred Org 3")
    _, field_id = _create_farm_and_field(client, token)

    mock_task.delay.return_value = MagicMock(id="pred-task-id-001")

    res = client.post(f"/fields/{field_id}/prediction/run", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["task_id"] == "pred-task-id-001"
    assert data["status"] == "queued"
    mock_task.delay.assert_called_once_with(field_id)


# ---------- Celery task unit test ----------

@patch("app.tasks.prediction.predict_yield")
def test_run_field_prediction_task_stores_result(mock_predict, client, db):
    """Celery task calls predict_yield and stores a YieldPrediction row."""
    from app.tasks.prediction import run_field_prediction

    mock_predict.return_value = {
        "predicted_yield_t_ha": 5.8,
        "confidence_low": 5.1,
        "confidence_high": 6.5,
        "features_json": {"ndvi_mean_last4w": 0.68},
    }

    token = _register_and_login(client, "pred4@test.com", "Pred Org 4")
    _, field_id = _create_farm_and_field(client, token)

    with patch("app.tasks.prediction.SessionLocal", return_value=db):
        result = run_field_prediction(field_id)

    assert result["predicted_yield_t_ha"] == pytest.approx(5.8)

    predictions = (
        db.query(YieldPrediction)
        .filter(YieldPrediction.field_id == uuid.UUID(field_id))
        .all()
    )
    assert len(predictions) == 1
    assert predictions[0].predicted_yield_t_ha == pytest.approx(5.8)
