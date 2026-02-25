"""Tests for Farm and Field CRUD API endpoints."""
import pytest

# Sample GeoJSON polygon for a small field (~1 ha)
SAMPLE_POLYGON = {
    "type": "Polygon",
    "coordinates": [[
        [30.5, 50.5],
        [30.51, 50.5],
        [30.51, 50.51],
        [30.5, 50.51],
        [30.5, 50.5],
    ]],
}


def _register_and_login(client, email="test@farm.com", org_name="Test Org", password="pass"):
    client.post("/auth/register", json={"org_name": org_name, "email": email, "password": password})
    res = client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


# --- Farm tests ---

def test_create_farm(client):
    token = _register_and_login(client, "agro1@farm.com", "Farm Org 1")
    res = client.post("/farms", json={"name": "North Farm"}, headers=_auth(token))
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "North Farm"
    assert "id" in data
    assert "org_id" in data


def test_list_farms(client):
    token = _register_and_login(client, "agro2@farm.com", "Farm Org 2")
    client.post("/farms", json={"name": "Farm A"}, headers=_auth(token))
    client.post("/farms", json={"name": "Farm B"}, headers=_auth(token))
    res = client.get("/farms", headers=_auth(token))
    assert res.status_code == 200
    assert len(res.json()) == 2


def test_get_farm_by_id(client):
    token = _register_and_login(client, "agro3@farm.com", "Farm Org 3")
    create = client.post("/farms", json={"name": "Riverside"}, headers=_auth(token))
    farm_id = create.json()["id"]
    res = client.get(f"/farms/{farm_id}", headers=_auth(token))
    assert res.status_code == 200
    assert res.json()["name"] == "Riverside"


def test_update_farm(client):
    token = _register_and_login(client, "agro4@farm.com", "Farm Org 4")
    create = client.post("/farms", json={"name": "Old Name"}, headers=_auth(token))
    farm_id = create.json()["id"]
    res = client.put(f"/farms/{farm_id}", json={"name": "New Name"}, headers=_auth(token))
    assert res.status_code == 200
    assert res.json()["name"] == "New Name"


def test_delete_farm(client):
    token = _register_and_login(client, "agro5@farm.com", "Farm Org 5")
    create = client.post("/farms", json={"name": "To Delete"}, headers=_auth(token))
    farm_id = create.json()["id"]
    del_res = client.delete(f"/farms/{farm_id}", headers=_auth(token))
    assert del_res.status_code == 204
    get_res = client.get(f"/farms/{farm_id}", headers=_auth(token))
    assert get_res.status_code == 404


def test_farm_not_found(client):
    token = _register_and_login(client, "agro6@farm.com", "Farm Org 6")
    fake_id = "00000000-0000-0000-0000-000000000000"
    res = client.get(f"/farms/{fake_id}", headers=_auth(token))
    assert res.status_code == 404


def test_cross_org_farm_access_denied(client):
    token_a = _register_and_login(client, "orgA@farm.com", "Org A")
    token_b = _register_and_login(client, "orgB@farm.com", "Org B")
    create = client.post("/farms", json={"name": "Org A Farm"}, headers=_auth(token_a))
    farm_id = create.json()["id"]
    res = client.get(f"/farms/{farm_id}", headers=_auth(token_b))
    assert res.status_code == 403


# --- Field tests ---

def _create_farm(client, token, name="Test Farm"):
    return client.post("/farms", json={"name": name}, headers=_auth(token)).json()["id"]


def test_create_field_with_geometry(client):
    token = _register_and_login(client, "field1@farm.com", "Field Org 1")
    farm_id = _create_farm(client, token)
    res = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "Field A", "geojson": SAMPLE_POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    )
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Field A"
    assert data["crop_type"] == "wheat"
    assert data["geojson"] is not None
    assert data["geojson"]["type"] == "Polygon"
    assert data["area_ha"] is not None
    assert data["area_ha"] > 0


def test_create_field_without_geometry(client):
    token = _register_and_login(client, "field2@farm.com", "Field Org 2")
    farm_id = _create_farm(client, token)
    res = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "Bare Field"},
        headers=_auth(token),
    )
    assert res.status_code == 201
    data = res.json()
    assert data["geojson"] is None


def test_list_fields(client):
    token = _register_and_login(client, "field3@farm.com", "Field Org 3")
    farm_id = _create_farm(client, token)
    client.post(f"/farms/{farm_id}/fields", json={"name": "F1"}, headers=_auth(token))
    client.post(f"/farms/{farm_id}/fields", json={"name": "F2"}, headers=_auth(token))
    res = client.get(f"/farms/{farm_id}/fields", headers=_auth(token))
    assert res.status_code == 200
    assert len(res.json()) == 2


def test_get_field_by_id(client):
    token = _register_and_login(client, "field4@farm.com", "Field Org 4")
    farm_id = _create_farm(client, token)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "West Block", "geojson": SAMPLE_POLYGON},
        headers=_auth(token),
    )
    field_id = create.json()["id"]
    res = client.get(f"/fields/{field_id}", headers=_auth(token))
    assert res.status_code == 200
    assert res.json()["name"] == "West Block"


def test_update_field(client):
    token = _register_and_login(client, "field5@farm.com", "Field Org 5")
    farm_id = _create_farm(client, token)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "Old Field", "crop_type": "corn"},
        headers=_auth(token),
    )
    field_id = create.json()["id"]
    res = client.put(
        f"/fields/{field_id}",
        json={"crop_type": "sunflower"},
        headers=_auth(token),
    )
    assert res.status_code == 200
    assert res.json()["crop_type"] == "sunflower"


def test_delete_field(client):
    token = _register_and_login(client, "field6@farm.com", "Field Org 6")
    farm_id = _create_farm(client, token)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "To Remove"},
        headers=_auth(token),
    )
    field_id = create.json()["id"]
    del_res = client.delete(f"/fields/{field_id}", headers=_auth(token))
    assert del_res.status_code == 204
    get_res = client.get(f"/fields/{field_id}", headers=_auth(token))
    assert get_res.status_code == 404


def test_geojson_endpoint(client):
    token = _register_and_login(client, "field7@farm.com", "Field Org 7")
    farm_id = _create_farm(client, token)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "GeoJSON Field", "geojson": SAMPLE_POLYGON, "crop_type": "wheat"},
        headers=_auth(token),
    )
    field_id = create.json()["id"]
    res = client.get(f"/fields/{field_id}/geojson", headers=_auth(token))
    assert res.status_code == 200
    data = res.json()
    assert data["type"] == "Feature"
    assert data["geometry"]["type"] == "Polygon"
    assert data["properties"]["crop_type"] == "wheat"
    assert data["id"] == field_id


def test_geometry_round_trip(client):
    """GeoJSON polygon saved and retrieved without coordinate loss."""
    token = _register_and_login(client, "field8@farm.com", "Field Org 8")
    farm_id = _create_farm(client, token)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "RT Field", "geojson": SAMPLE_POLYGON},
        headers=_auth(token),
    )
    assert create.status_code == 201
    geojson = create.json()["geojson"]
    original_coords = SAMPLE_POLYGON["coordinates"][0]
    retrieved_coords = geojson["coordinates"][0]
    for orig, ret in zip(original_coords, retrieved_coords):
        assert abs(orig[0] - ret[0]) < 1e-6
        assert abs(orig[1] - ret[1]) < 1e-6


def test_cross_org_field_access_denied(client):
    token_a = _register_and_login(client, "fieldA@farm.com", "Field Org A")
    token_b = _register_and_login(client, "fieldB@farm.com", "Field Org B")
    farm_id = _create_farm(client, token_a)
    create = client.post(
        f"/farms/{farm_id}/fields",
        json={"name": "Restricted"},
        headers=_auth(token_a),
    )
    field_id = create.json()["id"]
    res = client.get(f"/fields/{field_id}", headers=_auth(token_b))
    assert res.status_code == 403
