"""Stage 2 tests: wishlist, reviews, coupons, catalog sorting/paging, stats, receipts."""

from __future__ import annotations

from server.db import Database
from tests.conftest import auth_headers, login_user, register_user


def test_wishlist_crud_move_to_cart_isolation_and_checkout_cleanup(client):
    token_a, _ = register_user(client, "Wish A", "wisha@example.com", "pass1234")
    token_b, _ = register_user(client, "Wish B", "wishb@example.com", "pass1234")
    h_a = auth_headers(token_a)
    h_b = auth_headers(token_b)

    # Add game 2 and 3 to A's wishlist
    assert client.post("/api/wishlist", headers=h_a, json={"game_id": 2}).status_code == 201
    assert client.post("/api/wishlist", headers=h_a, json={"game_id": 2}).status_code == 409
    assert client.post("/api/wishlist", headers=h_a, json={"game_id": 3}).status_code == 201

    # Catalog reflects wishlisted flag for A, not B
    games_a = {g["id"]: g for g in client.get("/api/games", headers=h_a).get_json()["games"]}
    games_b = {g["id"]: g for g in client.get("/api/games", headers=h_b).get_json()["games"]}
    assert games_a[2]["wishlisted"] is True
    assert games_b[2]["wishlisted"] is False

    # B cannot see or delete A's wishlist item
    assert client.get("/api/wishlist", headers=h_b).get_json() == {"items": [], "count": 0}
    assert client.delete("/api/wishlist/2", headers=h_b).status_code == 404

    # Move game 2 from wishlist to cart
    moved = client.post("/api/wishlist/2/move-to-cart", headers=h_a)
    assert moved.status_code == 201
    assert moved.get_json()["item"]["game_id"] == 2
    assert [i["game_id"] for i in client.get("/api/wishlist", headers=h_a).get_json()["items"]] == [
        3
    ]

    # Add game 3 to cart directly and check out -> game 3 auto-removed from wishlist
    assert client.post("/api/cart", headers=h_a, json={"game_id": 3}).status_code == 201
    co = client.post("/api/payments/checkout", headers=h_a, json={"payment_method": "Visa"})
    assert co.status_code == 201
    assert client.get("/api/wishlist", headers=h_a).get_json()["count"] == 0

    # Cannot wishlist an owned game
    assert client.post("/api/wishlist", headers=h_a, json={"game_id": 2}).status_code == 409


def test_reviews_owned_only_upsert_delete_and_average_rating(client):
    token_a, _ = login_user(client, "nguyenvanan@example.com", "123456")  # owns game 1
    h_a = auth_headers(token_a)

    # Cannot review unowned game 2 -> 403
    assert (
        client.post(
            "/api/games/2/reviews",
            headers=h_a,
            json={"rating": 5, "comment": "Unowned"},
        ).status_code
        == 403
    )

    # Buy game 2 so A can review it
    assert client.post("/api/cart", headers=h_a, json={"game_id": 2}).status_code == 201
    assert (
        client.post(
            "/api/payments/checkout", headers=h_a, json={"payment_method": "Cash"}
        ).status_code
        == 201
    )

    # Invalid rating rejected
    assert (
        client.post("/api/games/2/reviews", headers=h_a, json={"rating": 6}).status_code == 400
    )

    # Create review (game 2 already has 1 seeded review rated 4)
    created = client.post(
        "/api/games/2/reviews",
        headers=h_a,
        json={"rating": 5, "comment": "Xuất sắc!"},
    )
    assert created.status_code == 201
    assert created.get_json()["review_count"] == 2
    assert created.get_json()["average_rating"] == 4.5

    # Upsert updates same user's review
    updated = client.post(
        "/api/games/2/reviews",
        headers=h_a,
        json={"rating": 2, "comment": "Sửa lại đánh giá"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["review_count"] == 2
    assert updated.get_json()["average_rating"] == 3.0

    # Delete own review restores seeded average
    assert client.delete("/api/games/2/reviews/me", headers=h_a).status_code == 200
    assert client.delete("/api/games/2/reviews/me", headers=h_a).status_code == 404
    rev_list = client.get("/api/games/2/reviews").get_json()
    assert rev_list["review_count"] == 1
    assert rev_list["average_rating"] == 4.0


def test_coupons_validation_discount_distribution_and_single_use(client):
    token_a, _ = register_user(client, "Coupon User", "coupon@example.com", "pass1234")
    h_a = auth_headers(token_a)

    # Public list excludes EXPIRED50
    codes = {c["code"] for c in client.get("/api/coupons").get_json()["coupons"]}
    assert "WELCOME10" in codes and "GAMER100K" in codes and "VIP20" in codes
    assert "EXPIRED50" not in codes

    # Add game 3 (990,000) and game 4 (1,190,000) -> subtotal = 2,180,000
    assert client.post("/api/cart", headers=h_a, json={"game_id": 3}).status_code == 201
    assert client.post("/api/cart", headers=h_a, json={"game_id": 4}).status_code == 201

    # Expired coupon rejected
    exp = client.post("/api/coupons/validate", headers=h_a, json={"code": "EXPIRED50"})
    assert exp.status_code == 400

    # Valid fixed coupon
    val = client.post("/api/coupons/validate", headers=h_a, json={"code": "gamer100k"})
    assert val.status_code == 200
    vdata = val.get_json()
    assert vdata["discount_amount"] == 100000
    assert vdata["final_total"] == 2080000

    # Checkout with WELCOME10 (10% of 2,180,000 = 218,000)
    co = client.post(
        "/api/payments/checkout",
        headers=h_a,
        json={"payment_method": "PayPal", "coupon_code": "WELCOME10"},
    )
    assert co.status_code == 201
    cdata = co.get_json()
    assert cdata["subtotal"] == 2180000
    assert cdata["discount_amount"] == 218000
    assert cdata["total_paid"] == 1962000
    assert cdata["coupon_code"] == "WELCOME10"
    assert sum(p["amount"] for p in cdata["payments"]) == cdata["total_paid"]
    assert sum(p["discount_amount"] for p in cdata["payments"]) == cdata["discount_amount"]

    # Same user cannot reuse WELCOME10
    assert client.post("/api/cart", headers=h_a, json={"game_id": 5}).status_code == 201
    reuse = client.post("/api/coupons/validate", headers=h_a, json={"code": "WELCOME10"})
    assert reuse.status_code == 409

    # Min order enforced for VIP20 (game 5 is 1,390,000 < 1,500,000)
    min_err = client.post("/api/coupons/validate", headers=h_a, json={"code": "VIP20"})
    assert min_err.status_code == 400


def test_catalog_sorting_price_range_and_pagination(client):
    asc = client.get("/api/games?sort=price_asc").get_json()["games"]
    assert [g["price"] for g in asc] == sorted(g["price"] for g in asc)

    desc = client.get("/api/games?sort=price_desc").get_json()["games"]
    assert [g["price"] for g in desc] == sorted((g["price"] for g in desc), reverse=True)

    names = client.get("/api/games?sort=name_asc").get_json()["games"]
    assert [g["name"] for g in names] == sorted((g["name"] for g in names), key=str.lower)

    rated = client.get("/api/games?sort=rating_desc").get_json()["games"]
    assert rated[0]["average_rating"] == 5.0

    ranged = client.get("/api/games?min_price=1000000&max_price=1200000").get_json()
    assert ranged["total"] == 2
    assert {g["name"] for g in ranged["games"]} == {"Cyberpunk 2077", "Elden Ring"}

    page2 = client.get("/api/games?page=2&per_page=2").get_json()
    assert page2["total"] == 5
    assert page2["page"] == 2
    assert page2["per_page"] == 2
    assert len(page2["games"]) == 2

    assert client.get("/api/games?sort=invalid").status_code == 400
    assert client.get("/api/games?min_price=999&max_price=100").status_code == 400


def test_user_stats_receipt_isolation_and_extended_seed(client, app):
    token_a, _ = login_user(client, "nguyenvanan@example.com", "123456")
    token_b, _ = register_user(client, "Other Buyer", "other@example.com", "pass1234")
    h_a = auth_headers(token_a)
    h_b = auth_headers(token_b)

    stats = client.get("/api/users/me/stats", headers=h_a).get_json()
    assert stats["owned_count"] == 1
    assert stats["total_spent"] == 1290000
    assert stats["review_count"] == 1
    assert stats["favorite_genre"] == "Action"

    txs = client.get("/api/transactions", headers=h_a).get_json()["transactions"]
    tx_id = txs[0]["id"]

    # JSON receipt
    rec = client.get(f"/api/transactions/{tx_id}/receipt", headers=h_a)
    assert rec.status_code == 200
    assert rec.get_json()["receipt"]["game_name"] == "GTA 5"

    # Markdown receipt
    md = client.get(f"/api/transactions/{tx_id}/receipt?format=markdown", headers=h_a)
    assert md.status_code == 200
    assert "text/markdown" in md.headers["content-type"]
    assert "GTA 5" in md.get_data(as_text=True)

    # Cross-user isolation on receipt
    assert client.get(f"/api/transactions/{tx_id}/receipt", headers=h_b).status_code == 404

    # Extended seed is idempotent (adds 10 games once -> 15 total)
    db: Database = app.extensions["db"]
    assert db.seed_extended_games() == 10
    assert db.seed_extended_games() == 0
    assert client.get("/api/games").get_json()["total"] == 15
