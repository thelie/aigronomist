"""Tests for authentication endpoints and JWT utilities."""
import pytest
from jose import JWTError

from app.auth.utils import hash_password, verify_password, create_access_token, decode_token


# --- Unit tests for utility functions ---

def test_hash_and_verify_password():
    hashed = hash_password("mysecret")
    assert hashed != "mysecret"
    assert verify_password("mysecret", hashed)


def test_wrong_password_fails_verification():
    hashed = hash_password("correct")
    assert not verify_password("wrong", hashed)


def test_create_and_decode_token():
    token = create_access_token({"sub": "user-123"})
    payload = decode_token(token)
    assert payload["sub"] == "user-123"
    assert "exp" in payload


def test_decode_invalid_token_raises():
    with pytest.raises(JWTError):
        decode_token("not.a.valid.token")


# --- Integration tests for API endpoints ---

def test_register_creates_user_and_org(client):
    response = client.post("/auth/register", json={
        "org_name": "Green Farm Co",
        "email": "agro@example.com",
        "password": "secret123",
    })
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_register_duplicate_email_fails(client):
    payload = {"org_name": "Farm A", "email": "dup@example.com", "password": "pass123"}
    client.post("/auth/register", json=payload)
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 400


def test_login_success(client):
    client.post("/auth/register", json={
        "org_name": "Sunny Fields",
        "email": "farmer@example.com",
        "password": "mypassword",
    })
    response = client.post("/auth/login", json={
        "email": "farmer@example.com",
        "password": "mypassword",
    })
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_wrong_password(client):
    client.post("/auth/register", json={
        "org_name": "Org X",
        "email": "user2@example.com",
        "password": "correct",
    })
    response = client.post("/auth/login", json={
        "email": "user2@example.com",
        "password": "wrong",
    })
    assert response.status_code == 401


def test_me_endpoint_returns_user(client):
    client.post("/auth/register", json={
        "org_name": "My Org",
        "email": "me@example.com",
        "password": "pass",
    })
    login = client.post("/auth/login", json={"email": "me@example.com", "password": "pass"})
    token = login.json()["access_token"]

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "me@example.com"
    assert data["role"] == "agronomist"


def test_me_endpoint_without_token_fails(client):
    response = client.get("/auth/me")
    # FastAPI HTTPBearer returns 403 (no credentials) or 401 (invalid)
    assert response.status_code in (401, 403)


def test_me_endpoint_with_invalid_token_fails(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert response.status_code == 401
