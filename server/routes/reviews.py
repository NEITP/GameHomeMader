"""Game review endpoints with ownership enforcement and rating aggregation."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import optional_auth, require_auth
from server.db import format_timestamp, utc_now_str
from server.routes.helpers import error_response, get_json_dict

reviews_bp = Blueprint("reviews", __name__, url_prefix="/api/games/<int:game_id>/reviews")

MAX_COMMENT_LENGTH = 1000

REVIEWS_SQL = (
    "SELECT r.id, r.user_id, r.game_id, u.name AS user_name, r.rating, r.comment, "
    "r.created_at, r.updated_at "
    "FROM reviews r "
    "INNER JOIN users u ON u.id = r.user_id "
    "WHERE r.game_id = ? "
    "ORDER BY r.updated_at DESC, r.id DESC"
)


def _serialize_review(row: dict) -> dict:
    return {
        "id": int(row["id"]),
        "user_id": int(row["user_id"]),
        "game_id": int(row["game_id"]),
        "user_name": row["user_name"],
        "rating": int(row["rating"]),
        "comment": row["comment"],
        "created_at": format_timestamp(row["created_at"]),
        "updated_at": format_timestamp(row["updated_at"]),
    }


@reviews_bp.get("")
@optional_auth
def list_reviews(game_id: int):
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        game = conn.fetchone("SELECT id FROM games WHERE id = ?", (game_id,))
        if game is None:
            return error_response("Game not found", 404)
        rows = conn.fetchall(REVIEWS_SQL, (game_id,))

    reviews = [_serialize_review(row) for row in rows]
    avg_rating = round(sum(r["rating"] for r in reviews) / len(reviews), 2) if reviews else None
    return (
        jsonify(
            {
                "reviews": reviews,
                "average_rating": avg_rating,
                "review_count": len(reviews),
            }
        ),
        200,
    )


@reviews_bp.post("")
@require_auth
def upsert_review(game_id: int):
    data, err = get_json_dict()
    if err is not None:
        return err

    rating = data.get("rating")
    if type(rating) is not int or not (1 <= rating <= 5):
        return error_response("rating must be an integer between 1 and 5", 400)

    comment = data.get("comment", "")
    if not isinstance(comment, str):
        return error_response("comment must be a string", 400)
    cleaned_comment = comment.strip()
    if len(cleaned_comment) > MAX_COMMENT_LENGTH:
        return error_response(f"comment must be at most {MAX_COMMENT_LENGTH} characters", 400)

    user_id = int(g.current_user["id"])
    now = utc_now_str()
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        game = conn.fetchone("SELECT id FROM games WHERE id = ?", (game_id,))
        if game is None:
            return error_response("Game not found", 404)

        owned = conn.fetchone(
            "SELECT id FROM transactions "
            "WHERE user_id = ? AND game_id = ? AND status = 'completed'",
            (user_id, game_id),
        )
        if owned is None:
            return error_response("You must own this game before reviewing it", 403)

        existing = conn.fetchone(
            "SELECT id FROM reviews WHERE user_id = ? AND game_id = ?",
            (user_id, game_id),
        )
        if existing is not None:
            conn.execute_rowcount(
                "UPDATE reviews SET rating = ?, comment = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (rating, cleaned_comment, now, int(existing["id"]), user_id),
            )
            status_code = 200
            review_id = int(existing["id"])
        else:
            review_id = conn.insert_returning_id(
                "INSERT INTO reviews (user_id, game_id, rating, comment, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, game_id, rating, cleaned_comment, now, now),
            )
            status_code = 201

        saved = conn.fetchone(
            "SELECT r.id, r.user_id, r.game_id, u.name AS user_name, r.rating, r.comment, "
            "r.created_at, r.updated_at FROM reviews r "
            "INNER JOIN users u ON u.id = r.user_id WHERE r.id = ?",
            (review_id,),
        )
        agg = conn.fetchone(
            "SELECT AVG(rating) AS avg_rating, COUNT(*) AS cnt FROM reviews WHERE game_id = ?",
            (game_id,),
        )

    avg_rating = round(float(agg["avg_rating"]), 2) if agg and agg["avg_rating"] else None
    return (
        jsonify(
            {
                "review": _serialize_review(saved),
                "average_rating": avg_rating,
                "review_count": int(agg["cnt"]) if agg else 0,
            }
        ),
        status_code,
    )


@reviews_bp.delete("/me")
@require_auth
def delete_my_review(game_id: int):
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        deleted = conn.execute_rowcount(
            "DELETE FROM reviews WHERE user_id = ? AND game_id = ?",
            (user_id, game_id),
        )
    if deleted == 0:
        return error_response("Review not found", 404)
    return jsonify({"deleted_game_id": game_id}), 200
