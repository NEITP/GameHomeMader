"""Shared validation, query, and serialization helpers for API routes."""

from __future__ import annotations

import re
from typing import Any

from flask import jsonify, request

from server.db import DatabaseConnection, format_timestamp

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 6
MAX_PASSWORD_LENGTH = 128
MAX_FIELD_LENGTH = 255


def error_response(message: str, status_code: int):
    return jsonify({"error": message}), status_code


def get_json_dict() -> tuple[dict[str, Any] | None, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, error_response("Request body must be a JSON object", 400)
    return data, None


def validate_name(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Name must be a string"
    cleaned = value.strip()
    if not cleaned:
        return None, "Name is required"
    if len(cleaned) > MAX_FIELD_LENGTH:
        return None, "Name is too long"
    return cleaned, None


def validate_email(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Email must be a string"
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > MAX_FIELD_LENGTH or not EMAIL_RE.match(cleaned):
        return None, "A valid email address is required"
    return cleaned, None


def validate_password(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str):
        return None, "Password must be a string"
    if len(value) < MIN_PASSWORD_LENGTH:
        return None, f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
    if len(value) > MAX_PASSWORD_LENGTH:
        return None, f"Password must be at most {MAX_PASSWORD_LENGTH} characters"
    return value, None


def parse_bool_param(value: str | None) -> bool:
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "yes"}


def serialize_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "email": row["email"],
    }


def serialize_game(
    row: dict[str, Any],
    *,
    owned: bool = False,
    in_cart: bool = False,
    wishlisted: bool = False,
    average_rating: float | None = None,
    review_count: int = 0,
) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "genre": row["genre"],
        "description": row["description"],
        "price": int(row["price"]),
        "demo_file": row["demo_file"],
        "images": row["images"],
        "videos": row["videos"],
        "owned": bool(owned),
        "in_cart": bool(in_cart),
        "wishlisted": bool(wishlisted),
        "average_rating": round(float(average_rating), 2) if average_rating is not None else None,
        "review_count": int(review_count),
    }


def serialize_cart_item(row: dict[str, Any]) -> dict[str, Any]:
    game_row = {
        "id": row["game_id"],
        "name": row["name"],
        "genre": row["genre"],
        "description": row["description"],
        "price": row["game_price"],
        "demo_file": row["demo_file"],
        "images": row["images"],
        "videos": row["videos"],
    }
    return {
        "transaction_id": int(row["transaction_id"]),
        "game_id": int(row["game_id"]),
        "price": int(row["price"]),
        "created_at": format_timestamp(row["created_at"]),
        "game": serialize_game(game_row, owned=False, in_cart=True),
    }


def get_user_game_status(
    conn: DatabaseConnection,
    user_id: int | None,
) -> tuple[set[int], set[int]]:
    """Return (owned_game_ids, cart_game_ids) for the given user."""
    if user_id is None:
        return set(), set()

    rows = conn.fetchall(
        "SELECT game_id, status FROM transactions "
        "WHERE user_id = ? AND status IN ('completed', 'pending')",
        (user_id,),
    )
    owned_ids: set[int] = set()
    cart_ids: set[int] = set()
    for row in rows:
        game_id = int(row["game_id"])
        if row["status"] == "completed":
            owned_ids.add(game_id)
        elif row["status"] == "pending":
            cart_ids.add(game_id)
    return owned_ids, cart_ids


def get_user_wishlist_ids(conn: DatabaseConnection, user_id: int | None) -> set[int]:
    """Return game IDs currently in the user's wishlist."""
    if user_id is None:
        return set()
    rows = conn.fetchall("SELECT game_id FROM wishlists WHERE user_id = ?", (user_id,))
    return {int(row["game_id"]) for row in rows}


def get_games_rating_stats(conn: DatabaseConnection) -> dict[int, tuple[float, int]]:
    """Return {game_id: (average_rating, review_count)} across all reviewed games."""
    rows = conn.fetchall(
        "SELECT game_id, AVG(rating) AS avg_rating, COUNT(*) AS review_count "
        "FROM reviews GROUP BY game_id"
    )
    stats: dict[int, tuple[float, int]] = {}
    for row in rows:
        stats[int(row["game_id"])] = (float(row["avg_rating"]), int(row["review_count"]))
    return stats
