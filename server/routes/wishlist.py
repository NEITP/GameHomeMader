"""Wishlist endpoints allowing users to save games and move them to cart."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import is_integrity_error, utc_now_str
from server.routes.helpers import (
    error_response,
    get_games_rating_stats,
    get_json_dict,
    serialize_cart_item,
    serialize_game,
)

wishlist_bp = Blueprint("wishlist", __name__, url_prefix="/api/wishlist")

WISHLIST_SQL = (
    "SELECT w.game_id, w.created_at, g.name, g.genre, g.description, g.price, "
    "g.demo_file, g.images, g.videos "
    "FROM wishlists w "
    "INNER JOIN games g ON g.id = w.game_id "
    "WHERE w.user_id = ? "
    "ORDER BY w.created_at DESC, w.id DESC"
)


@wishlist_bp.get("")
@require_auth
def list_wishlist():
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(WISHLIST_SQL, (user_id,))
        rating_stats = get_games_rating_stats(conn)

    items = []
    for row in rows:
        gid = int(row["game_id"])
        avg_r, rev_cnt = rating_stats.get(gid, (None, 0))
        game_row = {
            "id": gid,
            "name": row["name"],
            "genre": row["genre"],
            "description": row["description"],
            "price": row["price"],
            "demo_file": row["demo_file"],
            "images": row["images"],
            "videos": row["videos"],
        }
        items.append(
            {
                "game_id": gid,
                "created_at": str(row["created_at"] or ""),
                "game": serialize_game(
                    game_row,
                    owned=False,
                    in_cart=False,
                    wishlisted=True,
                    average_rating=avg_r,
                    review_count=rev_cnt,
                ),
            }
        )
    return jsonify({"items": items, "count": len(items)}), 200


@wishlist_bp.post("")
@require_auth
def add_to_wishlist():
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

            owned = conn.fetchone(
                "SELECT id FROM transactions "
                "WHERE user_id = ? AND game_id = ? AND status = 'completed'",
                (user_id, game_id),
            )
            if owned is not None:
                return error_response("Game is already owned", 409)

            existing = conn.fetchone(
                "SELECT id FROM wishlists WHERE user_id = ? AND game_id = ?",
                (user_id, game_id),
            )
            if existing is not None:
                return error_response("Game is already in wishlist", 409)

            conn.insert_returning_id(
                "INSERT INTO wishlists (user_id, game_id, created_at) VALUES (?, ?, ?)",
                (user_id, game_id, now),
            )
            rating_stats = get_games_rating_stats(conn)
    except Exception as exc:
        if is_integrity_error(exc):
            return error_response("Game is already in wishlist", 409)
        raise

    avg_r, rev_cnt = rating_stats.get(game_id, (None, 0))
    return (
        jsonify(
            {
                "item": {
                    "game_id": game_id,
                    "created_at": now,
                    "game": serialize_game(
                        game,
                        owned=False,
                        in_cart=False,
                        wishlisted=True,
                        average_rating=avg_r,
                        review_count=rev_cnt,
                    ),
                }
            }
        ),
        201,
    )


@wishlist_bp.delete("/<int:game_id>")
@require_auth
def remove_from_wishlist(game_id: int):
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        removed = conn.execute_rowcount(
            "DELETE FROM wishlists WHERE user_id = ? AND game_id = ?",
            (user_id, game_id),
        )
    if removed == 0:
        return error_response("Game is not in wishlist", 404)
    return jsonify({"removed_game_id": game_id}), 200


@wishlist_bp.post("/<int:game_id>/move-to-cart")
@require_auth
def move_to_cart(game_id: int):
    user_id = int(g.current_user["id"])
    now = utc_now_str()
    db = current_app.extensions["db"]
    try:
        with db.transaction() as conn:
            wished = conn.fetchone(
                "SELECT id FROM wishlists WHERE user_id = ? AND game_id = ?",
                (user_id, game_id),
            )
            if wished is None:
                return error_response("Game is not in wishlist", 404)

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

            conn.execute_rowcount(
                "DELETE FROM wishlists WHERE user_id = ? AND game_id = ?",
                (user_id, game_id),
            )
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
