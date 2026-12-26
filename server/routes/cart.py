"""Shopping cart endpoints backed by pending transactions."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import is_integrity_error, utc_now_str
from server.routes.helpers import error_response, get_json_dict, serialize_cart_item

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")

CART_ITEMS_SQL = (
    "SELECT t.id AS transaction_id, t.game_id, t.price, t.created_at, "
    "g.name, g.genre, g.description, g.price AS game_price, "
    "g.demo_file, g.images, g.videos "
    "FROM transactions t "
    "INNER JOIN games g ON g.id = t.game_id "
    "WHERE t.user_id = ? AND t.status = 'pending' "
    "ORDER BY t.id ASC"
)


@cart_bp.get("")
@require_auth
def get_cart():
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(CART_ITEMS_SQL, (user_id,))

    items = [serialize_cart_item(row) for row in rows]
    total = sum(item["price"] for item in items)
    return jsonify({"items": items, "total": total}), 200


@cart_bp.post("")
@require_auth
def add_to_cart():
    data, err = get_json_dict()
    if err is not None:
        return err

    game_id = data.get("game_id")
    if type(game_id) is not int or game_id <= 0:
        return error_response("game_id must be a positive integer", 400)

    user_id = int(g.current_user["id"])
    now = utc_now_str()
    db = current_app.extensions["db"]
    try:
        with db.transaction() as conn:
            game = conn.fetchone(
                "SELECT id, name, genre, description, price, demo_file, images, videos "
                "FROM games WHERE id = ?",
                (game_id,),
            )
            if game is None:
                return error_response("Game not found", 404)

            existing = conn.fetchone(
                "SELECT status FROM transactions "
                "WHERE user_id = ? AND game_id = ? AND status IN ('completed', 'pending')",
                (user_id, game_id),
            )
            if existing is not None:
                if existing["status"] == "completed":
                    return error_response("Game is already owned", 409)
                return error_response("Game is already in cart", 409)

            price = int(game["price"])
            tx_id = conn.insert_returning_id(
                "INSERT INTO transactions "
                "(user_id, game_id, price, status, created_at, updated_at) "
                "VALUES (?, ?, ?, 'pending', ?, ?)",
                (user_id, game_id, price, now, now),
            )
    except Exception as exc:
        if is_integrity_error(exc):
            return error_response("Game is already owned or in cart", 409)
        raise

    item = serialize_cart_item(
        {
            "transaction_id": tx_id,
            "game_id": game_id,
            "price": price,
            "created_at": now,
            "name": game["name"],
            "genre": game["genre"],
            "description": game["description"],
            "game_price": game["price"],
            "demo_file": game["demo_file"],
            "images": game["images"],
            "videos": game["videos"],
        }
    )
    return jsonify({"item": item}), 201


@cart_bp.delete("")
@require_auth
def clear_cart():
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        cleared = conn.execute_rowcount(
            "DELETE FROM transactions WHERE user_id = ? AND status = 'pending'",
            (user_id,),
        )
    return jsonify({"cleared_count": cleared}), 200


@cart_bp.delete("/<int:game_id>")
@require_auth
def remove_from_cart(game_id: int):
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        removed = conn.execute_rowcount(
            "DELETE FROM transactions WHERE user_id = ? AND game_id = ? AND status = 'pending'",
            (user_id, game_id),
        )

    if removed == 0:
        return error_response("Game is not in cart", 404)
    return jsonify({"removed_game_id": game_id}), 200
