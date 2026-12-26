"""User transaction history and receipt endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, g, jsonify, request

from server.auth import require_auth
from server.db import format_timestamp
from server.routes.helpers import error_response

transactions_bp = Blueprint("transactions", __name__, url_prefix="/api/transactions")

TRANSACTIONS_SQL = (
    "SELECT t.id, t.user_id, t.game_id, g.name AS game_name, g.genre AS game_genre, "
    "t.price, t.status, t.created_at, t.updated_at, "
    "p.payment_method, p.amount AS paid_amount, p.discount_amount, p.coupon_code, "
    "p.transaction_id_number "
    "FROM transactions t "
    "INNER JOIN games g ON g.id = t.game_id "
    "LEFT JOIN payments p ON p.transaction_id = t.id "
    "WHERE t.user_id = ? "
    "ORDER BY t.created_at DESC, t.id DESC"
)

RECEIPT_SQL = (
    "SELECT t.id, t.user_id, t.game_id, g.name AS game_name, g.genre AS game_genre, "
    "t.price, t.status, t.created_at, t.updated_at, "
    "p.payment_method, p.amount AS paid_amount, p.discount_amount, p.coupon_code, "
    "p.transaction_id_number, u.name AS buyer_name, u.email AS buyer_email "
    "FROM transactions t "
    "INNER JOIN games g ON g.id = t.game_id "
    "INNER JOIN users u ON u.id = t.user_id "
    "LEFT JOIN payments p ON p.transaction_id = t.id "
    "WHERE t.id = ? AND t.user_id = ? AND t.status = 'completed'"
)


@transactions_bp.get("")
@require_auth
def list_transactions():
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(TRANSACTIONS_SQL, (user_id,))

    transactions = [
        {
            "id": int(row["id"]),
            "user_id": int(row["user_id"]),
            "game_id": int(row["game_id"]),
            "game_name": row["game_name"],
            "price": int(row["price"]),
            "paid_amount": (
                int(row["paid_amount"]) if row["paid_amount"] is not None else int(row["price"])
            ),
            "discount_amount": int(row["discount_amount"] or 0),
            "coupon_code": row["coupon_code"],
            "status": row["status"],
            "created_at": format_timestamp(row["created_at"]),
            "updated_at": format_timestamp(row["updated_at"]),
            "payment_method": row["payment_method"],
            "transaction_id_number": row["transaction_id_number"],
        }
        for row in rows
    ]
    return jsonify({"transactions": transactions}), 200


@transactions_bp.get("/<int:tx_id>/receipt")
@require_auth
def get_receipt(tx_id: int):
    user_id = int(g.current_user["id"])
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        row = conn.fetchone(RECEIPT_SQL, (tx_id, user_id))

    if row is None:
        return error_response("Completed transaction not found", 404)

    paid = int(row["paid_amount"]) if row["paid_amount"] is not None else int(row["price"])
    discount = int(row["discount_amount"] or 0)
    receipt = {
        "transaction_id": int(row["id"]),
        "transaction_id_number": row["transaction_id_number"] or "",
        "buyer_name": row["buyer_name"],
        "buyer_email": row["buyer_email"],
        "game_id": int(row["game_id"]),
        "game_name": row["game_name"],
        "game_genre": row["game_genre"],
        "payment_method": row["payment_method"] or "",
        "original_price": int(row["price"]),
        "discount_amount": discount,
        "coupon_code": row["coupon_code"],
        "paid_amount": paid,
        "purchased_at": format_timestamp(row["updated_at"]),
    }

    if request.args.get("format", "").strip().lower() == "markdown":
        lines = [
            f"# Games Traders Receipt #{receipt['transaction_id']}",
            "",
            f"- **Receipt ID:** `{receipt['transaction_id_number']}`",
            f"- **Buyer:** {receipt['buyer_name']} ({receipt['buyer_email']})",
            f"- **Game:** {receipt['game_name']} ({receipt['game_genre']})",
            f"- **Payment Method:** {receipt['payment_method']}",
            f"- **Original Price:** {receipt['original_price']:,} VND",
            f"- **Discount:** {receipt['discount_amount']:,} VND"
            + (f" (`{receipt['coupon_code']}`)" if receipt["coupon_code"] else ""),
            f"- **Total Paid:** {receipt['paid_amount']:,} VND",
            f"- **Purchased At:** {receipt['purchased_at']} UTC",
        ]
        return Response("\n".join(lines) + "\n", mimetype="text/markdown")

    return jsonify({"receipt": receipt}), 200
