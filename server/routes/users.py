"""User profile update endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import generate_token, hash_password, require_auth
from server.db import is_integrity_error
from server.routes.helpers import (
    error_response,
    get_json_dict,
    serialize_user,
    validate_email,
    validate_name,
    validate_password,
)

users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.put("/me")
@require_auth
def update_me():
    data, err = get_json_dict()
    if err is not None:
        return err

    has_name = "name" in data and data["name"] is not None
    has_email = "email" in data and data["email"] is not None
    has_password = "password" in data and data["password"] is not None
    if not (has_name or has_email or has_password):
        return error_response("Provide at least one field to update", 400)

    user_id = int(g.current_user["id"])
    new_name = g.current_user["name"]
    new_email = g.current_user["email"]
    new_password_hash: str | None = None

    if has_name:
        new_name, name_err = validate_name(data["name"])
        if name_err:
            return error_response(name_err, 400)

    if has_email:
        new_email, email_err = validate_email(data["email"])
        if email_err:
            return error_response(email_err, 400)

    if has_password:
        raw_password, pw_err = validate_password(data["password"])
        if pw_err:
            return error_response(pw_err, 400)
        new_password_hash = hash_password(raw_password)

    db = current_app.extensions["db"]
    try:
        with db.transaction() as conn:
            if has_email:
                conflict = conn.fetchone(
                    "SELECT id FROM users WHERE LOWER(email) = ? AND id <> ?",
                    (new_email, user_id),
                )
                if conflict is not None:
                    return error_response("Email is already in use", 409)

            if new_password_hash is not None:
                conn.execute_rowcount(
                    "UPDATE users SET name = ?, email = ?, password = ?, "
                    "token_version = token_version + 1 WHERE id = ?",
                    (new_name, new_email, new_password_hash, user_id),
                )
            else:
                conn.execute_rowcount(
                    "UPDATE users SET name = ?, email = ? WHERE id = ?",
                    (new_name, new_email, user_id),
                )

            updated = conn.fetchone(
                "SELECT id, name, email, token_version FROM users WHERE id = ?",
                (user_id,),
            )
    except Exception as exc:
        if is_integrity_error(exc):
            return error_response("Email is already in use", 409)
        raise

    response_payload: dict[str, object] = {"user": serialize_user(updated)}
    if new_password_hash is not None:
        response_payload["token"] = generate_token(
            user_id, token_version=int(updated.get("token_version", 1))
        )
    return jsonify(response_payload), 200


@users_bp.get("/me/stats")
@require_auth
def get_my_stats():
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        spend_row = conn.fetchone(
            "SELECT COALESCE(SUM(p.amount), 0) AS total_spent, "
            "COALESCE(SUM(p.discount_amount), 0) AS total_discount_saved "
            "FROM payments p INNER JOIN transactions t ON t.id = p.transaction_id "
            "WHERE t.user_id = ? AND t.status = 'completed'",
            (user_id,),
        )
        owned_row = conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM transactions "
            "WHERE user_id = ? AND status = 'completed'",
            (user_id,),
        )
        cart_row = conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM transactions WHERE user_id = ? AND status = 'pending'",
            (user_id,),
        )
        wishlist_row = conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM wishlists WHERE user_id = ?",
            (user_id,),
        )
        review_row = conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM reviews WHERE user_id = ?",
            (user_id,),
        )
        genre_row = conn.fetchone(
            "SELECT g.genre, COUNT(*) AS cnt FROM transactions t "
            "INNER JOIN games g ON g.id = t.game_id "
            "WHERE t.user_id = ? AND t.status = 'completed' "
            "GROUP BY g.genre ORDER BY cnt DESC, g.genre ASC LIMIT 1",
            (user_id,),
        )
        method_rows = conn.fetchall(
            "SELECT p.payment_method, COUNT(*) AS cnt, COALESCE(SUM(p.amount), 0) AS total "
            "FROM payments p INNER JOIN transactions t ON t.id = p.transaction_id "
            "WHERE t.user_id = ? AND t.status = 'completed' "
            "GROUP BY p.payment_method ORDER BY cnt DESC, p.payment_method ASC",
            (user_id,),
        )

    payment_methods = [
        {
            "payment_method": row["payment_method"],
            "count": int(row["cnt"]),
            "total": int(row["total"]),
        }
        for row in method_rows
    ]
    return (
        jsonify(
            {
                "total_spent": int(spend_row["total_spent"]) if spend_row else 0,
                "total_discount_saved": (
                    int(spend_row["total_discount_saved"]) if spend_row else 0
                ),
                "owned_count": int(owned_row["cnt"]) if owned_row else 0,
                "cart_count": int(cart_row["cnt"]) if cart_row else 0,
                "wishlist_count": int(wishlist_row["cnt"]) if wishlist_row else 0,
                "review_count": int(review_row["cnt"]) if review_row else 0,
                "favorite_genre": genre_row["genre"] if genre_row else None,
                "payment_methods": payment_methods,
            }
        ),
        200,
    )
