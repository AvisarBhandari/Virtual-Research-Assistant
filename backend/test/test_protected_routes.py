import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User


@pytest.fixture
def client(db_session):
    return TestClient(app)


def register_and_login(client, email="a@example.com"):
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": "tester", "password": "password123"},
    )
    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "password123"},  # OAuth2 form
    )
    return response.json()["access_token"]


def test_valid_token_can_read_own_profile(client):
    token = register_and_login(client)
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "a@example.com"
    assert response.json()["role"] == "user"


def test_missing_token_is_rejected_with_401(client):
    assert client.get("/api/v1/users/me").status_code == 401


def test_garbage_token_is_rejected_with_401(client):
    response = client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_deactivated_user_gets_403_even_with_valid_token(client, db_session):
    token = register_and_login(client)
    user = db_session.query(User).filter_by(email="a@example.com").one()
    user.is_active = False
    db_session.commit()
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_register_cannot_choose_a_role(client, db_session):
    client.post(
        "/api/v1/auth/register",
        json={"email": "evil@example.com", "username": "evil",
              "password": "password123", "role": "admin"},
    )
    user = db_session.query(User).filter_by(email="evil@example.com").one()
    assert user.role == "user"