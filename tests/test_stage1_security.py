"""Stage 1 tests: token revocation, rate limiting, security headers, clear cart, Dockerfile."""

from __future__ import annotations

from pathlib import Path

from client.models import Transaction
from server.app import create_app
from tests.conftest import auth_headers, login_user, register_user

ROOT = Path(__file__).resolve().parents[1]


def test_logout_revokes_bearer_token(client):
    token, _ = register_user(client, "Revoke User", "revoke@example.com", "secret123")
    assert client.get("/api/auth/me", headers=auth_headers(token)).status_code == 200

    out = client.post("/api/auth/logout", headers=auth_headers(token))
    assert out.status_code == 200
    assert out.get_json() == {"status": "logged_out"}

    # Reusing the revoked token must fail immediately with 401
    assert client.get("/api/auth/me", headers=auth_headers(token)).status_code == 401
    assert client.get("/api/cart", headers=auth_headers(token)).status_code == 401


def test_password_change_invalidates_old_tokens_and_issues_fresh_one(client):
    old_token, _ = register_user(client, "Rotate User", "rotate@example.com", "oldpass123")
    resp = client.put(
        "/api/users/me",
        headers=auth_headers(old_token),
        json={"password": "newpassword123"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    new_token = data.get("token")
    assert new_token and new_token != old_token

    # Old token is immediately invalidated by token_version bump
    assert client.get("/api/auth/me", headers=auth_headers(old_token)).status_code == 401
    # Newly issued token works immediately
    assert client.get("/api/auth/me", headers=auth_headers(new_token)).status_code == 200


def test_auth_rate_limiter_and_max_password_length(tmp_path: Path):
    db_path = tmp_path / "rl.db"
    rl_app = create_app(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SECRET_KEY": "rl-test-secret",
            "AUTH_RATE_LIMIT": 3,
            "AUTH_RATE_WINDOW_SECONDS": 60,
            "SEED_DEMO_DATA": True,
        }
    )
    rl_app.config["TESTING"] = True
    rl_client = rl_app.test_client()
    try:
        for _ in range(3):
            r = rl_client.post(
                "/api/auth/login",
                json={"email": "nguyenvanan@example.com", "password": "wrong"},
            )
            assert r.status_code == 401
        blocked = rl_client.post(
            "/api/auth/login",
            json={"email": "nguyenvanan@example.com", "password": "wrong"},
        )
        assert blocked.status_code == 429
        assert int(blocked.headers.get("Retry-After", "0")) >= 1

        # Password exceeding 128 chars rejected on register
        rl_app.extensions["auth_rate_limiter"].reset()
        long_pw = rl_client.post(
            "/api/auth/register",
            json={"name": "Long", "email": "long@example.com", "password": "x" * 129},
        )
        assert long_pw.status_code == 400
    finally:
        rl_app.extensions["db"].close()


def test_security_headers_and_clear_cart(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "no-referrer"
    assert health.headers["Cache-Control"] == "no-store"

    token, _ = login_user(client, "nguyenvanan@example.com", "123456")
    headers = auth_headers(token)
    assert client.post("/api/cart", headers=headers, json={"game_id": 2}).status_code == 201
    assert client.post("/api/cart", headers=headers, json={"game_id": 3}).status_code == 201

    cleared = client.delete("/api/cart", headers=headers)
    assert cleared.status_code == 200
    assert cleared.get_json() == {"cleared_count": 2}
    assert client.get("/api/cart", headers=headers).get_json() == {"items": [], "total": 0}


def test_transaction_model_preserves_flat_receipt_fields():
    tx = Transaction.from_dict(
        {
            "id": 9,
            "user_id": 1,
            "game_id": 2,
            "game_name": "Cyberpunk 2077",
            "price": 1090000,
            "status": "completed",
            "payment_method": "Visa",
            "transaction_id_number": "uuid-receipt-9",
        }
    )
    assert tx.game_name == "Cyberpunk 2077"
    assert tx.payment_method == "Visa"
    assert tx.transaction_id_number == "uuid-receipt-9"


def test_dockerfile_hardening():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "requirements-server.txt" in dockerfile
    assert "USER gamestraders" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "/api/health" in dockerfile
    server_reqs = (ROOT / "requirements-server.txt").read_text(encoding="utf-8")
    assert "PySide6" not in server_reqs
