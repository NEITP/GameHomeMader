"""Atomic checkout and payment recording endpoint with optional coupon support."""

from __future__ import annotations

import uuid

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import utc_now_str
from server.routes.coupons import evaluate_coupon
from server.routes.helpers import error_response, get_json_dict

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")

ALLOWED_PAYMENT_METHODS = {
    "cash": "Cash",
    "credit card": "Credit Card",
    "paypal": "PayPal",
    "visa": "Visa",
}

PENDING_TX_SQL_SQLITE = (
    "SELECT id, game_id, price FROM transactions "
    "WHERE user_id = ? AND status = 'pending' ORDER BY id ASC"
)
PENDING_TX_SQL_PG = (
    "SELECT id, game_id, price FROM transactions "
    "WHERE user_id = ? AND status = 'pending' ORDER BY id ASC FOR UPDATE"
)


def _normalize_payment_method(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.strip().lower().split())
    return ALLOWED_PAYMENT_METHODS.get(normalized)


def _distribute_discount(prices: list[int], total_discount: int) -> list[int]:
    """Distribute an integer discount proportionally so shares sum to total_discount."""
    subtotal = sum(prices)
    if total_discount <= 0 or subtotal <= 0:
        return [0] * len(prices)

    shares: list[int] = []
    assigned = 0
    for idx, price in enumerate(prices):
        if idx == len(prices) - 1:
            share = total_discount - assigned
        else:
            share = (total_discount * price) // subtotal
        share = max(0, min(price, share))
        shares.append(share)
        assigned += share

    # Ensure rounding remainder is absorbed cleanly within item prices.
    remainder = total_discount - assigned
    for idx in range(len(shares)):
        if remainder == 0:
            break
        room = prices[idx] - shares[idx]
        if remainder > 0 and room > 0:
            take = min(room, remainder)
            shares[idx] += take
            remainder -= take
    return shares


@payments_bp.post("/checkout")
@require_auth
def checkout():
    data, err = get_json_dict()
    if err is not None:
        return err

    payment_method = _normalize_payment_method(data.get("payment_method"))
    if payment_method is None:
        return error_response(
            "Invalid payment method. Allowed: Cash, Credit Card, PayPal, Visa",
            400,
        )

    raw_coupon = data.get("coupon_code")
    coupon_code_input = raw_coupon.strip() if isinstance(raw_coupon, str) else ""

    user_id = int(g.current_user["id"])
    now = utc_now_str()
    db = current_app.extensions["db"]
    pending_sql = PENDING_TX_SQL_PG if db.db_type == "postgresql" else PENDING_TX_SQL_SQLITE

    payments: list[dict[str, object]] = []
    completed_game_ids: list[int] = []
    total_paid = 0
    applied_code: str | None = None
    total_discount = 0
    subtotal = 0

    with db.transaction() as conn:
        pending_rows = conn.fetchall(pending_sql, (user_id,))
        if not pending_rows:
            return error_response("Cart is empty", 400)

        prices = [int(row["price"]) for row in pending_rows]
        subtotal = sum(prices)

        coupon_row: dict | None = None
        if coupon_code_input:
            coupon_row, total_discount, error_info = evaluate_coupon(
                conn, coupon_code_input, user_id, subtotal
            )
            if error_info is not None:
                return error_response(error_info[0], error_info[1])
            assert coupon_row is not None
            applied_code = str(coupon_row["code"])

        discounts = _distribute_discount(prices, total_discount)

        for row, item_discount in zip(pending_rows, discounts):
            tx_id = int(row["id"])
            game_id = int(row["game_id"])
            item_price = int(row["price"])
            amount = max(0, item_price - item_discount)
            tx_number = str(uuid.uuid4())

            payment_id = conn.insert_returning_id(
                "INSERT INTO payments "
                "(transaction_id, payment_method, amount, discount_amount, "
                "coupon_code, transaction_id_number) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (tx_id, payment_method, amount, item_discount, applied_code, tx_number),
            )
            conn.execute_rowcount(
                "UPDATE transactions SET status = 'completed', updated_at = ? "
                "WHERE id = ? AND user_id = ? AND status = 'pending'",
                (now, tx_id, user_id),
            )
            conn.execute_rowcount(
                "DELETE FROM wishlists WHERE user_id = ? AND game_id = ?",
                (user_id, game_id),
            )

            payments.append(
                {
                    "id": payment_id,
                    "transaction_id": tx_id,
                    "game_id": game_id,
                    "payment_method": payment_method,
                    "amount": amount,
                    "discount_amount": item_discount,
                    "coupon_code": applied_code,
                    "transaction_id_number": tx_number,
                }
            )
            completed_game_ids.append(game_id)
            total_paid += amount

        if coupon_row is not None:
            conn.insert_returning_id(
                "INSERT INTO coupon_redemptions "
                "(coupon_id, user_id, discount_amount, redeemed_at) VALUES (?, ?, ?, ?)",
                (int(coupon_row["id"]), user_id, total_discount, now),
            )
            conn.execute_rowcount(
                "UPDATE coupons SET used_count = used_count + 1 WHERE id = ?",
                (int(coupon_row["id"]),),
            )

    return (
        jsonify(
            {
                "payments": payments,
                "subtotal": subtotal,
                "discount_amount": total_discount,
                "coupon_code": applied_code,
                "total_paid": total_paid,
                "completed_game_ids": completed_game_ids,
            }
        ),
        201,
    )
