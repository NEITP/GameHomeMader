"""Coupon listing and cart discount validation endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import DatabaseConnection, format_timestamp
from server.routes.helpers import error_response, get_json_dict

coupons_bp = Blueprint("coupons", __name__, url_prefix="/api/coupons")


def _is_expired(expires_at: object) -> bool:
    if not expires_at:
        return False
    text = format_timestamp(expires_at)
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return False
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return dt < now


def compute_discount(coupon: dict, subtotal: int) -> int:
    """Compute integer VND discount amount capped at the cart subtotal."""
    if subtotal <= 0:
        return 0
    if coupon["discount_type"] == "percent":
        discount = (subtotal * int(coupon["discount_value"])) // 100
    else:
        discount = int(coupon["discount_value"])
    return max(0, min(subtotal, discount))


def evaluate_coupon(
    conn: DatabaseConnection,
    code: str,
    user_id: int,
    subtotal: int,
) -> tuple[dict | None, int, tuple[str, int] | None]:
    """Validate a coupon inside an open DB transaction.

    Returns (coupon_row, discount_amount, error_tuple_or_none).
    """
    normalized = code.strip().upper()
    if not normalized:
        return None, 0, ("Coupon code is required", 400)

    coupon = conn.fetchone(
        "SELECT id, code, discount_type, discount_value, min_order_amount, "
        "max_uses, used_count, expires_at, active FROM coupons WHERE UPPER(code) = ?",
        (normalized,),
    )
    if coupon is None:
        return None, 0, ("Coupon code not found", 404)
    if not int(coupon["active"]):
        return None, 0, ("Coupon is no longer active", 400)
    if _is_expired(coupon["expires_at"]):
        return None, 0, ("Coupon has expired", 400)
    if int(coupon["used_count"]) >= int(coupon["max_uses"]):
        return None, 0, ("Coupon usage limit reached", 409)

    redeemed = conn.fetchone(
        "SELECT id FROM coupon_redemptions WHERE coupon_id = ? AND user_id = ?",
        (int(coupon["id"]), user_id),
    )
    if redeemed is not None:
        return None, 0, ("Coupon has already been redeemed by your account", 409)

    min_order = int(coupon["min_order_amount"])
    if subtotal < min_order:
        return (
            None,
            0,
            (f"Minimum order amount for {coupon['code']} is {min_order:,} VND", 400),
        )

    discount_amount = compute_discount(coupon, subtotal)
    return coupon, discount_amount, None


@coupons_bp.get("")
def list_active_coupons():
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(
            "SELECT code, discount_type, discount_value, min_order_amount, "
            "max_uses, used_count, expires_at, active FROM coupons "
            "WHERE active = 1 ORDER BY code ASC"
        )
    coupons = [
        {
            "code": row["code"],
            "discount_type": row["discount_type"],
            "discount_value": int(row["discount_value"]),
            "min_order_amount": int(row["min_order_amount"]),
            "remaining_uses": max(0, int(row["max_uses"]) - int(row["used_count"])),
            "expires_at": format_timestamp(row["expires_at"]) if row["expires_at"] else None,
        }
        for row in rows
        if not _is_expired(row["expires_at"])
        and int(row["used_count"]) < int(row["max_uses"])
    ]
    return jsonify({"coupons": coupons}), 200


@coupons_bp.post("/validate")
@require_auth
def validate_coupon_endpoint():
    data, err = get_json_dict()
    if err is not None:
        return err

    raw_code = data.get("code")
    if not isinstance(raw_code, str) or not raw_code.strip():
        return error_response("Coupon code is required", 400)

    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        row = conn.fetchone(
            "SELECT COALESCE(SUM(price), 0) AS subtotal FROM transactions "
            "WHERE user_id = ? AND status = 'pending'",
            (user_id,),
        )
        subtotal = int(row["subtotal"]) if row else 0
        if subtotal <= 0:
            return error_response("Cart is empty", 400)

        coupon, discount_amount, error_info = evaluate_coupon(conn, raw_code, user_id, subtotal)
        if error_info is not None:
            return error_response(error_info[0], error_info[1])

    assert coupon is not None
    return (
        jsonify(
            {
                "valid": True,
                "code": coupon["code"],
                "discount_type": coupon["discount_type"],
                "discount_value": int(coupon["discount_value"]),
                "subtotal": subtotal,
                "discount_amount": discount_amount,
                "final_total": subtotal - discount_amount,
            }
        ),
        200,
    )
