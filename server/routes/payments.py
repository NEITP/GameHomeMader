"""Atomic checkout and payment recording endpoint."""

from __future__ import annotations

import uuid

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import utc_now_str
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

    user_id = int(g.current_user["id"])
    now = utc_now_str()
    db = current_app.extensions["db"]
    pending_sql = PENDING_TX_SQL_PG if db.db_type == "postgresql" else PENDING_TX_SQL_SQLITE

    payments: list[dict[str, object]] = []
    completed_game_ids: list[int] = []
    total_paid = 0

    with db.transaction() as conn:
        pending_rows = conn.fetchall(pending_sql, (user_id,))
        if not pending_rows:
            return error_response("Cart is empty", 400)

        for row in pending_rows:
            tx_id = int(row["id"])
            game_id = int(row["game_id"])
            amount = int(row["price"])
            tx_number = str(uuid.uuid4())

            payment_id = conn.insert_returning_id(
                "INSERT INTO payments "
                "(transaction_id, payment_method, amount, transaction_id_number) "
                "VALUES (?, ?, ?, ?)",
                (tx_id, payment_method, amount, tx_number),
            )
            conn.execute_rowcount(
                "UPDATE transactions SET status = 'completed', updated_at = ? "
                "WHERE id = ? AND user_id = ? AND status = 'pending'",
                (now, tx_id, user_id),
            )

            payments.append(
                {
                    "id": payment_id,
                    "transaction_id": tx_id,
                    "game_id": game_id,
                    "payment_method": payment_method,
                    "amount": amount,
                    "transaction_id_number": tx_number,
                }
            )
            completed_game_ids.append(game_id)
            total_paid += amount

    return (
        jsonify(
            {
                "payments": payments,
                "total_paid": total_paid,
                "completed_game_ids": completed_game_ids,
            }
        ),
        201,
    )
