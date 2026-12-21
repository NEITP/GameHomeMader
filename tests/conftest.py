"""Pytest fixtures for backend API tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from server.app import create_app


@pytest.fixture()
def app(tmp_path: Path):
    db_path = tmp_path / "test_gamestraders.db"
    application = create_app(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SECRET_KEY": "test-secret-key-not-for-production",
            "TOKEN_EXPIRES_SECONDS": 3600,
            "SEED_DEMO_DATA": True,
            "FLASK_DEBUG": False,
        }
    )
    application.config["TESTING"] = True
    yield application
    application.extensions["db"].close()


@pytest.fixture()
def client(app):
    return app.test_client()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login_user(client, email: str, password: str) -> tuple[str, dict]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()
    return data["token"], data["user"]


def register_user(client, name: str, email: str, password: str) -> tuple[str, dict]:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.get_data(as_text=True)
    data = resp.get_json()
    return data["token"], data["user"]
