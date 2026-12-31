import os

os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.routes import alerts, auth, deployments, metrics
from core.config import get_settings
from core.rate_limiter import limiter
from db.base import Base
from db.session import get_db
from models.user import User
from services import realtime_service


@pytest.fixture
def sessions():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


@pytest.fixture
def client(sessions):
    app = FastAPI()
    app.state.limiter = limiter
    for route in (auth, deployments, alerts, metrics):
        app.include_router(route.router, prefix="/api")

    def _db():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = _db
    return TestClient(app)


def guest_headers(client):
    data = client.post("/api/auth/guest").json()
    return {"Authorization": f"Bearer {data['access_token']}", "X-CSRF-Token": data["csrf_token"]}


def test_guest_can_look_but_not_change(client):
    headers = guest_headers(client)
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "guest"
    assert client.get("/api/deployments", headers=headers).status_code == 200
    body = {"name": "demo", "repo_url": "https://github.com/a/b"}
    for path, payload in [
        ("/api/deployments", body),
        ("/api/deployments/1/restart", None),
        ("/api/deployments/1/rollback", None),
        ("/api/alerts/1/acknowledge", None),
    ]:
        response = client.post(path, headers=headers, json=payload)
        assert (response.status_code, response.json()["detail"]) == (403, "Guest access is read-only"), path


def test_guest_can_be_turned_off(client, monkeypatch):
    client.post("/api/auth/guest")
    monkeypatch.setattr(get_settings(), "guest_login_enabled", False)
    assert client.post("/api/auth/guest").status_code == 404
    assert client.post("/api/auth/refresh").status_code == 401


@pytest.mark.parametrize("role", ["user", "admin"])
def test_guest_never_gets_a_normal_account(client, sessions, role):
    with sessions() as db:
        db.add(User(email=get_settings().guest_email, password_hash="x", role=role))
        db.commit()
    assert client.post("/api/auth/guest").status_code == 404


def test_guest_address_cannot_be_registered(client):
    payload = {"email": get_settings().guest_email, "password": "a-test-password"}
    assert client.post("/api/auth/register", json=payload).status_code == 400


def test_docker_stats_are_averaged(monkeypatch):
    outputs = {"ps": "aaa\nbbb", "stats": "1.50% 10.00%\n0.50% 20.00%"}
    monkeypatch.setattr(realtime_service, "_docker", lambda command, *_: outputs[command])
    assert realtime_service._get_docker_stats() == {"cpu": 1.0, "memory": 15.0}


def test_no_containers_means_no_reading(monkeypatch):
    monkeypatch.setattr(realtime_service, "_docker", lambda *_: "")
    assert realtime_service._get_docker_stats() is None


def test_metrics_endpoint_returns_only_real_readings(client):
    realtime_service.metrics_history.clear()
    headers = guest_headers(client)
    assert client.get("/api/metrics", headers=headers).json()["points"] == []
