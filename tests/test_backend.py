"""Comprehensive tests for the Games Traders Flask REST API."""

from __future__ import annotations

import uuid

from server.db import Database
from tests.conftest import auth_headers, login_user, register_user


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "database": "sqlite"}


def test_register_validation_and_duplicate_email(client):
    # Valid registration
    resp = client.post(
        "/api/auth/register",
        json={"name": "Player One", "email": "Player1@Example.com", "password": "secretpassword"},
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["token"]
    assert data["user"]["email"] == "player1@example.com"
    assert "password" not in data["user"]

    # Duplicate email (case-insensitive)
    dup = client.post(
        "/api/auth/register",
        json={"name": "Duplicate", "email": "player1@example.com", "password": "secretpassword"},
    )
    assert dup.status_code == 409
    assert "error" in dup.get_json()

    # Short password
    short_pw = client.post(
        "/api/auth/register",
        json={"name": "Short", "email": "short@example.com", "password": "123"},
    )
    assert short_pw.status_code == 400

    # Bad email
    bad_email = client.post(
        "/api/auth/register",
        json={"name": "Bad", "email": "not-an-email", "password": "secretpassword"},
    )
    assert bad_email.status_code == 400

    # Empty name
    empty_name = client.post(
        "/api/auth/register",
        json={"name": "   ", "email": "noname@example.com", "password": "secretpassword"},
    )
    assert empty_name.status_code == 400


def test_demo_login_wrong_password_and_auth_me(client):
    token, user = login_user(client, "nguyenvanan@example.com", "123456")
    assert user["email"] == "nguyenvanan@example.com"
    assert "password" not in user

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "nguyenvanan@example.com", "password": "wrong-password"},
    )
    assert wrong_pw.status_code == 401
    assert "error" in wrong_pw.get_json()

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )
    assert unknown.status_code == 401

    me_resp = client.get("/api/auth/me", headers=auth_headers(token))
    assert me_resp.status_code == 200
    assert me_resp.get_json() == {"user": user}


def test_protected_endpoints_require_auth(client):
    protected = [
        ("GET", "/api/auth/me"),
        ("PUT", "/api/users/me"),
        ("GET", "/api/library"),
        ("GET", "/api/cart"),
        ("POST", "/api/cart"),
        ("DELETE", "/api/cart/1"),
        ("POST", "/api/payments/checkout"),
        ("GET", "/api/transactions"),
    ]
    for method, path in protected:
        resp = client.open(path, method=method)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"

        bad = client.open(path, method=method, headers=auth_headers("forged.invalid.token"))
        assert bad.status_code == 401, f"{method} {path} accepted invalid token"


def test_update_profile_and_email_conflict(client):
    token_a, _ = register_user(client, "Alice", "alice@example.com", "alice123")
    register_user(client, "Bob", "bob@example.com", "bob12345")

    # Conflict with Bob's email
    conflict = client.put(
        "/api/users/me",
        headers=auth_headers(token_a),
        json={"email": "bob@example.com"},
    )
    assert conflict.status_code == 409

    # Invalid short password
    short_pw = client.put(
        "/api/users/me",
        headers=auth_headers(token_a),
        json={"password": "123"},
    )
    assert short_pw.status_code == 400

    # Empty update rejected
    empty_update = client.put("/api/users/me", headers=auth_headers(token_a), json={})
    assert empty_update.status_code == 400

    # Valid update including password
    updated = client.put(
        "/api/users/me",
        headers=auth_headers(token_a),
        json={"name": "Alice Updated", "email": "alice2@example.com", "password": "newpassword"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["user"]["name"] == "Alice Updated"
    assert updated.get_json()["user"]["email"] == "alice2@example.com"
    assert "password" not in updated.get_json()["user"]

    # Old password fails, new password works
    old_login = client.post(
        "/api/auth/login",
        json={"email": "alice2@example.com", "password": "alice123"},
    )
    assert old_login.status_code == 401
    login_user(client, "alice2@example.com", "newpassword")


def test_games_list_search_genre_exclude_owned_and_sqli_defense(client):
    # Anonymous catalog returns all 5 seeded games
    resp = client.get("/api/games")
    assert resp.status_code == 200
    games = resp.get_json()["games"]
    assert len(games) == 5
    assert all(isinstance(g["price"], int) for g in games)
    assert all(g["owned"] is False and g["in_cart"] is False for g in games)

    # Case-insensitive search matches name/genre/description
    search_resp = client.get("/api/games?q=fromsoftware")
    assert [g["name"] for g in search_resp.get_json()["games"]] == ["Elden Ring"]

    # Search MUST NOT match image/video URLs
    url_search = client.get("/api/games?q=youtube.com")
    assert url_search.get_json()["games"] == []

    # LIKE wildcard characters treated literally
    wildcard_search = client.get("/api/games?q=%")
    assert wildcard_search.get_json()["games"] == []

    # SQL injection payload returns empty list, never all games
    sqli_resp = client.get("/api/games", query_string={"q": "' OR 1=1 --"})
    assert sqli_resp.status_code == 200
    assert sqli_resp.get_json()["games"] == []

    # Genre filter (exact case-insensitive match)
    genre_resp = client.get("/api/games?genre=action")
    assert {g["name"] for g in genre_resp.get_json()["games"]} == {
        "GTA 5",
        "God of War Ragnarok",
    }

    # Authenticated demo user owns GTA 5 (id 1)
    token, _ = login_user(client, "nguyenvanan@example.com", "123456")
    auth_games = client.get("/api/games", headers=auth_headers(token)).get_json()["games"]
    gta = next(g for g in auth_games if g["id"] == 1)
    assert gta["owned"] is True
    assert gta["in_cart"] is False

    unowned = client.get(
        "/api/games?exclude_owned=true",
        headers=auth_headers(token),
    ).get_json()["games"]
    assert len(unowned) == 4
    assert all(g["id"] != 1 for g in unowned)

    # Single game detail & 404
    detail = client.get("/api/games/1", headers=auth_headers(token))
    assert detail.status_code == 200
    assert detail.get_json()["game"]["owned"] is True

    missing = client.get("/api/games/9999")
    assert missing.status_code == 404


def test_cart_checkout_library_and_transactions_flow(client):
    token, _ = login_user(client, "nguyenvanan@example.com", "123456")
    headers = auth_headers(token)

    # Empty cart checkout -> 400
    empty_checkout = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={"payment_method": "Visa"},
    )
    assert empty_checkout.status_code == 400

    # Invalid payment method -> 400
    bad_method = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={"payment_method": "Bitcoin"},
    )
    assert bad_method.status_code == 400

    # Already owned game (GTA 5, id 1) cannot be added to cart
    owned_add = client.post("/api/cart", headers=headers, json={"game_id": 1})
    assert owned_add.status_code == 409

    # Missing game -> 404
    missing_add = client.post("/api/cart", headers=headers, json={"game_id": 9999})
    assert missing_add.status_code == 404

    # Invalid game_id (bool or negative) -> 400
    assert client.post("/api/cart", headers=headers, json={"game_id": True}).status_code == 400
    assert client.post("/api/cart", headers=headers, json={"game_id": 0}).status_code == 400

    # Add Cyberpunk 2077 (2) and Elden Ring (4)
    add2 = client.post("/api/cart", headers=headers, json={"game_id": 2})
    assert add2.status_code == 201
    assert add2.get_json()["item"]["game_id"] == 2

    # Duplicate add -> 409
    dup_add = client.post("/api/cart", headers=headers, json={"game_id": 2})
    assert dup_add.status_code == 409

    add4 = client.post("/api/cart", headers=headers, json={"game_id": 4})
    assert add4.status_code == 201

    cart = client.get("/api/cart", headers=headers).get_json()
    assert len(cart["items"]) == 2
    assert cart["total"] == 1090000 + 1190000

    # Remove Elden Ring, verify missing delete returns 404, then re-add
    del_resp = client.delete("/api/cart/4", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.get_json() == {"removed_game_id": 4}
    assert client.delete("/api/cart/4", headers=headers).status_code == 404
    assert client.post("/api/cart", headers=headers, json={"game_id": 4}).status_code == 201

    # Case-insensitive payment method normalized cleanly
    checkout_resp = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={"payment_method": "  credit   card  "},
    )
    assert checkout_resp.status_code == 201
    checkout = checkout_resp.get_json()
    assert checkout["total_paid"] == 1090000 + 1190000
    assert checkout["completed_game_ids"] == [2, 4]
    assert len(checkout["payments"]) == 2
    for payment in checkout["payments"]:
        assert payment["payment_method"] == "Credit Card"
        uuid.UUID(payment["transaction_id_number"])

    # Cart is now empty
    assert client.get("/api/cart", headers=headers).get_json() == {"items": [], "total": 0}

    # Library includes GTA 5 (seeded), Cyberpunk 2077, and Elden Ring
    lib = client.get("/api/library", headers=headers).get_json()["games"]
    assert [g["id"] for g in lib] == [1, 2, 4]
    assert all(g["owned"] is True for g in lib)

    # Library search works and resists SQLi
    lib_q = client.get("/api/library?q=cyberpunk", headers=headers).get_json()["games"]
    assert [g["id"] for g in lib_q] == [2]
    lib_sqli = client.get("/api/library", query_string={"q": "' OR 1=1 --"}, headers=headers)
    assert lib_sqli.get_json()["games"] == []

    # Transactions history includes all 3 completed transactions with matching payments
    txs = client.get("/api/transactions", headers=headers).get_json()["transactions"]
    assert len(txs) == 3
    assert all(tx["status"] == "completed" and tx["payment_method"] for tx in txs)


def test_cross_user_isolation(client):
    token_a, user_a = register_user(client, "User A", "usera@example.com", "pass1234")
    token_b, user_b = register_user(client, "User B", "userb@example.com", "pass1234")

    # User A adds game 2 to cart and buys game 3
    add_3 = client.post("/api/cart", headers=auth_headers(token_a), json={"game_id": 3})
    assert add_3.status_code == 201
    checkout_a = client.post(
        "/api/payments/checkout",
        headers=auth_headers(token_a),
        json={"payment_method": "PayPal"},
    )
    assert checkout_a.status_code == 201
    add_2 = client.post("/api/cart", headers=auth_headers(token_a), json={"game_id": 2})
    assert add_2.status_code == 201

    # User B sees empty cart, empty library, empty transactions, and cannot delete User A's cart
    assert client.get("/api/cart", headers=auth_headers(token_b)).get_json() == {
        "items": [],
        "total": 0,
    }
    assert client.get("/api/library", headers=auth_headers(token_b)).get_json() == {"games": []}
    assert client.get("/api/transactions", headers=auth_headers(token_b)).get_json() == {
        "transactions": []
    }
    assert client.delete("/api/cart/2", headers=auth_headers(token_b)).status_code == 404

    # User A's cart item 2 and owned game 3 are unaffected
    cart_a = client.get("/api/cart", headers=auth_headers(token_a)).get_json()
    assert [i["game_id"] for i in cart_a["items"]] == [2]
    txs_resp = client.get("/api/transactions", headers=auth_headers(token_a))
    txs_a = txs_resp.get_json()["transactions"]
    assert all(tx["user_id"] == user_a["id"] for tx in txs_a)
    assert user_a["id"] != user_b["id"]


def test_seed_demo_data_is_idempotent_and_consistent(app):
    db: Database = app.extensions["db"]
    inserted = db.seed_demo_data()
    assert inserted == {"users": 0, "games": 0, "transactions": 0, "payments": 0}

    with db.transaction() as conn:
        mismatches = conn.fetchall(
            "SELECT t.id, t.price, p.amount FROM transactions t "
            "INNER JOIN payments p ON p.transaction_id = t.id "
            "WHERE t.price <> p.amount"
        )
        assert mismatches == []
        counts = {
            table: int(conn.fetchone(f"SELECT COUNT(*) AS count FROM {table}")["count"])
            for table in ("users", "games", "transactions", "payments")
        }
        assert counts == {"users": 5, "games": 5, "transactions": 5, "payments": 5}
