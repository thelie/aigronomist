"""
MVP Acceptance Tests — end-to-end scenarios using the full API stack.

These tests verify the complete user journeys described in the acceptance criteria:
  1. Agronomist registers → creates org + farm + field
  2. All data endpoints return correct structures
  3. Farmer role: can read org data, cannot create/update/delete
  4. Cross-org isolation: Org A data is invisible to Org B users
  5. Member invite: agronomist can create farmer users in their org
  6. All major API routes respond with expected status codes

No real Celery/satellite/weather/soil/Claude calls are made — Celery tasks mocked.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.models import (
    Farm, Field, SatelliteObservation, WeatherSnapshot,
    SoilProfile, YieldPrediction, Prescription,
)

POLYGON_GEOJSON = {
    "type": "Polygon",
    "coordinates": [[[30.5, 50.5], [30.51, 50.5], [30.51, 50.51], [30.5, 50.51], [30.5, 50.5]]],
}


# ============================================================
# Helper functions
# ============================================================

def _register(client, email, org, password="pass"):
    res = client.post("/auth/register", json={"org_name": org, "email": email, "password": password})
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def _login(client, email, password="pass"):
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _create_farm(client, token, name="Test Farm"):
    res = client.post("/farms", json={"name": name}, headers=_auth(token))
    assert res.status_code == 201, res.text
    return res.json()


def _create_field(client, token, farm_id, name="Test Field", with_geom=True):
    body = {
        "name": name,
        "crop_type": "wheat",
        "planting_date": "2026-03-01",
    }
    if with_geom:
        body["geojson"] = POLYGON_GEOJSON
    res = client.post(f"/farms/{farm_id}/fields", json=body, headers=_auth(token))
    assert res.status_code == 201, res.text
    return res.json()


# ============================================================
# 1. Complete agronomist registration and data flow
# ============================================================

class TestAgronomistFlow:
    """End-to-end journey: register → farm → field → check all data endpoints."""

    def test_register_creates_org_and_agronomist(self, client):
        token = _register(client, "agro1@accept.com", "Accept Org 1")
        res = client.get("/auth/me", headers=_auth(token))
        assert res.status_code == 200
        me = res.json()
        assert me["role"] == "agronomist"
        assert "org_id" in me

    def test_login_returns_token(self, client):
        _register(client, "agro2@accept.com", "Accept Org 2")
        token = _login(client, "agro2@accept.com")
        # Token is usable
        res = client.get("/auth/me", headers=_auth(token))
        assert res.status_code == 200

    def test_create_farm_and_field(self, client):
        token = _register(client, "agro3@accept.com", "Accept Org 3")
        farm = _create_farm(client, token)
        assert farm["name"] == "Test Farm"
        assert "id" in farm

        field = _create_field(client, token, farm["id"])
        assert field["name"] == "Test Field"
        assert field["crop_type"] == "wheat"
        assert field["area_ha"] is not None  # computed from GeoJSON
        assert field["geojson"] is not None

    def test_field_geojson_round_trip(self, client):
        """GeoJSON stored and returned correctly."""
        token = _register(client, "agro4@accept.com", "Accept Org 4")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.get(f"/fields/{field['id']}/geojson", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        assert data["type"] == "Feature"
        assert data["geometry"]["type"] == "Polygon"
        assert data["properties"]["crop_type"] == "wheat"

    def test_ndvi_endpoint_returns_list(self, client):
        token = _register(client, "agro5@accept.com", "Accept Org 5")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.get(f"/fields/{field['id']}/ndvi", headers=_auth(token))
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_weather_endpoint_returns_list(self, client):
        token = _register(client, "agro6@accept.com", "Accept Org 6")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.get(f"/fields/{field['id']}/weather", headers=_auth(token))
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_prediction_endpoint_returns_list(self, client):
        token = _register(client, "agro7@accept.com", "Accept Org 7")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.get(f"/fields/{field['id']}/prediction", headers=_auth(token))
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_prescriptions_endpoint_returns_list(self, client):
        token = _register(client, "agro8@accept.com", "Accept Org 8")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.get(f"/fields/{field['id']}/prescriptions", headers=_auth(token))
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_satellite_refresh_queues_task(self, client):
        token = _register(client, "agro9@accept.com", "Accept Org 9")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        with patch("app.routers.satellite.update_field_ndvi") as mock:
            mock.delay.return_value = MagicMock(id="sat-accept-task")
            res = client.post(f"/fields/{field['id']}/satellite/refresh", headers=_auth(token))

        assert res.status_code == 200
        assert res.json()["status"] == "queued"

    @patch("app.routers.prediction.run_field_prediction")
    def test_prediction_run_queues_task(self, mock_task, client):
        mock_task.delay.return_value = MagicMock(id="pred-accept-task")
        token = _register(client, "agro10@accept.com", "Accept Org 10")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.post(f"/fields/{field['id']}/prediction/run", headers=_auth(token))
        assert res.status_code == 200
        assert res.json()["status"] == "queued"

    @patch("app.routers.prescription.generate_field_prescription")
    def test_prescription_generate_queues_task(self, mock_task, client):
        mock_task.delay.return_value = MagicMock(id="rx-accept-task")
        token = _register(client, "agro11@accept.com", "Accept Org 11")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        res = client.post(f"/fields/{field['id']}/prescriptions/generate", headers=_auth(token))
        assert res.status_code == 200
        assert res.json()["status"] == "queued"


# ============================================================
# 2. Member invitation and farmer role enforcement
# ============================================================

class TestFarmerRole:
    """Farmer users can read their org data but cannot create/update/delete."""

    def _setup_org_with_farmer(self, client):
        """Create an org as agronomist, invite a farmer."""
        agro_token = _register(client, "agro_farmer_test@accept.com", "Farmer Test Org")
        farm = _create_farm(client, agro_token, "Farmer Test Farm")

        # Invite a farmer
        res = client.post(
            "/auth/members",
            json={"email": "farmer_user@accept.com", "password": "farmerpass", "role": "farmer"},
            headers=_auth(agro_token),
        )
        assert res.status_code == 201, res.text
        assert res.json()["role"] == "farmer"

        farmer_token = _login(client, "farmer_user@accept.com", "farmerpass")
        return agro_token, farmer_token, farm["id"]

    def test_farmer_can_read_farms(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.get("/farms", headers=_auth(farmer_token))
        assert res.status_code == 200
        farms = res.json()
        assert any(f["id"] == farm_id for f in farms)

    def test_farmer_cannot_create_farm(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.post("/farms", json={"name": "Farmer's Farm"}, headers=_auth(farmer_token))
        assert res.status_code == 403

    def test_farmer_cannot_update_farm(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.put(f"/farms/{farm_id}", json={"name": "New Name"}, headers=_auth(farmer_token))
        assert res.status_code == 403

    def test_farmer_cannot_delete_farm(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.delete(f"/farms/{farm_id}", headers=_auth(farmer_token))
        assert res.status_code == 403

    def test_farmer_can_read_fields(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        # Create a field as agronomist
        field = _create_field(client, agro_token, farm_id)
        # Farmer can read it
        res = client.get(f"/farms/{farm_id}/fields", headers=_auth(farmer_token))
        assert res.status_code == 200
        assert any(f["id"] == field["id"] for f in res.json())

    def test_farmer_cannot_invite_members(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.post(
            "/auth/members",
            json={"email": "new@accept.com", "password": "pass", "role": "farmer"},
            headers=_auth(farmer_token),
        )
        assert res.status_code == 403

    def test_farmer_role_stored_correctly(self, client):
        agro_token, farmer_token, farm_id = self._setup_org_with_farmer(client)
        res = client.get("/auth/me", headers=_auth(farmer_token))
        assert res.status_code == 200
        assert res.json()["role"] == "farmer"


# ============================================================
# 3. Cross-org isolation
# ============================================================

class TestCrossOrgIsolation:
    """Data from Org A is never visible to Org B users."""

    def test_farms_are_org_scoped(self, client):
        token_a = _register(client, "iso_a@accept.com", "Iso Org A")
        token_b = _register(client, "iso_b@accept.com", "Iso Org B")
        _create_farm(client, token_a, "Org A Farm")

        # Org B sees zero farms
        res = client.get("/farms", headers=_auth(token_b))
        assert res.status_code == 200
        assert res.json() == []

    def test_farm_detail_denied_cross_org(self, client):
        token_a = _register(client, "iso_c@accept.com", "Iso Org C")
        token_b = _register(client, "iso_d@accept.com", "Iso Org D")
        farm_a = _create_farm(client, token_a, "Org C Farm")

        res = client.get(f"/farms/{farm_a['id']}", headers=_auth(token_b))
        assert res.status_code == 403

    def test_field_ndvi_denied_cross_org(self, client):
        token_a = _register(client, "iso_e@accept.com", "Iso Org E")
        token_b = _register(client, "iso_f@accept.com", "Iso Org F")
        farm_a = _create_farm(client, token_a)
        field_a = _create_field(client, token_a, farm_a["id"])

        for endpoint in ["ndvi", "weather", "soil", "prediction", "prescriptions"]:
            res = client.get(f"/fields/{field_a['id']}/{endpoint}", headers=_auth(token_b))
            assert res.status_code == 403, f"Expected 403 for /{endpoint}, got {res.status_code}"

    def test_satellite_refresh_denied_cross_org(self, client):
        token_a = _register(client, "iso_g@accept.com", "Iso Org G")
        token_b = _register(client, "iso_h@accept.com", "Iso Org H")
        farm_a = _create_farm(client, token_a)
        field_a = _create_field(client, token_a, farm_a["id"])

        res = client.post(
            f"/fields/{field_a['id']}/satellite/refresh",
            headers=_auth(token_b),
        )
        assert res.status_code == 403


# ============================================================
# 4. Data integrity: stored data returns correct shape
# ============================================================

class TestDataIntegrity:
    """Verify that stored observations are returned with the expected structure."""

    def test_ndvi_timeseries_correct_shape(self, client, db):
        token = _register(client, "di1@accept.com", "DI Org 1")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        obs = SatelliteObservation(
            field_id=uuid.UUID(field["id"]),
            date=date(2026, 4, 1),
            ndvi_mean=0.68,
            ndvi_std=0.04,
            ndwi_mean=-0.05,
            cloud_cover_pct=8.0,
        )
        db.add(obs)
        db.commit()

        res = client.get(f"/fields/{field['id']}/ndvi", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        assert len(data) == 1
        assert data[0]["date"] == "2026-04-01"
        assert abs(data[0]["ndvi_mean"] - 0.68) < 0.001
        assert data[0]["cloud_cover_pct"] == pytest.approx(8.0)

    def test_weather_timeseries_correct_shape(self, client, db):
        token = _register(client, "di2@accept.com", "DI Org 2")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        snap = WeatherSnapshot(
            field_id=uuid.UUID(field["id"]),
            date=date(2026, 4, 1),
            temp_max=24.0,
            temp_min=12.0,
            rainfall_mm=5.0,
            eto_mm=3.0,
            forecast_json={"gdd": 8.0, "is_forecast": False},
        )
        db.add(snap)
        db.commit()

        res = client.get(f"/fields/{field['id']}/weather", headers=_auth(token))
        data = res.json()
        assert len(data) == 1
        assert data[0]["temp_max"] == pytest.approx(24.0)
        assert data[0]["gdd"] == pytest.approx(8.0)
        assert data[0]["is_forecast"] is False

    def test_yield_prediction_correct_shape(self, client, db):
        token = _register(client, "di3@accept.com", "DI Org 3")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        pred = YieldPrediction(
            field_id=uuid.UUID(field["id"]),
            predicted_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
            predicted_yield_t_ha=5.9,
            confidence_low=5.2,
            confidence_high=6.6,
            features_json={"ndvi_mean_last4w": 0.72},
        )
        db.add(pred)
        db.commit()

        res = client.get(f"/fields/{field['id']}/prediction", headers=_auth(token))
        data = res.json()
        assert len(data) == 1
        assert data[0]["predicted_yield_t_ha"] == pytest.approx(5.9)
        assert data[0]["confidence_low"] == pytest.approx(5.2)
        assert "features_json" in data[0]

    def test_prescription_correct_shape(self, client, db):
        token = _register(client, "di4@accept.com", "DI Org 4")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        p = Prescription(
            field_id=uuid.UUID(field["id"]),
            content_md="## Summary\nField is productive.",
            model_used="claude-sonnet-4-6",
            prompt_tokens=450,
            completion_tokens=110,
        )
        db.add(p)
        db.commit()

        res = client.get(f"/fields/{field['id']}/prescriptions", headers=_auth(token))
        data = res.json()
        assert len(data) == 1
        assert "productive" in data[0]["content_md"]
        assert data[0]["model_used"] == "claude-sonnet-4-6"

    def test_soil_profile_correct_shape(self, client, db):
        token = _register(client, "di5@accept.com", "DI Org 5")
        farm = _create_farm(client, token)
        field = _create_field(client, token, farm["id"])

        profile = SoilProfile(
            field_id=uuid.UUID(field["id"]),
            ph_h2o=6.8,
            organic_carbon_g_kg=18.0,
            clay_pct=28.0,
            sand_pct=40.0,
            silt_pct=32.0,
            field_capacity_vol_pct=27.5,
        )
        db.add(profile)
        db.commit()

        res = client.get(f"/fields/{field['id']}/soil", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        assert data["ph_h2o"] == pytest.approx(6.8)
        assert data["clay_pct"] == pytest.approx(28.0)
        assert data["field_id"] == field["id"]


# ============================================================
# 5. Authentication edge cases
# ============================================================

class TestAuthEdgeCases:
    def test_unauthenticated_access_denied(self, client):
        """No token → 401/403 for all protected endpoints."""
        res = client.get("/farms")
        assert res.status_code in (401, 403)

    def test_invalid_token_rejected(self, client):
        res = client.get("/farms", headers={"Authorization": "Bearer invalid.token.here"})
        assert res.status_code in (401, 403)

    def test_duplicate_email_rejected(self, client):
        _register(client, "dup@accept.com", "Dup Org")
        res = client.post(
            "/auth/register",
            json={"org_name": "Another Org", "email": "dup@accept.com", "password": "pass"},
        )
        assert res.status_code == 400

    def test_wrong_password_rejected(self, client):
        _register(client, "badpass@accept.com", "BadPass Org")
        res = client.post(
            "/auth/login",
            json={"email": "badpass@accept.com", "password": "wrong"},
        )
        assert res.status_code == 401

    def test_member_invite_invalid_role(self, client):
        token = _register(client, "inv_role@accept.com", "Inv Role Org")
        res = client.post(
            "/auth/members",
            json={"email": "x@accept.com", "password": "pass", "role": "superadmin"},
            headers=_auth(token),
        )
        assert res.status_code == 400

    def test_member_invite_duplicate_email(self, client):
        token = _register(client, "inv_dup@accept.com", "Inv Dup Org")
        # Invite once
        client.post(
            "/auth/members",
            json={"email": "member@accept.com", "password": "pass"},
            headers=_auth(token),
        )
        # Invite again → 400
        res = client.post(
            "/auth/members",
            json={"email": "member@accept.com", "password": "pass"},
            headers=_auth(token),
        )
        assert res.status_code == 400
