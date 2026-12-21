"""User transaction history endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import require_auth
from server.db import format_timestamp

transactions_bp = Blueprint("transactions", __name__, url_prefix="/api/transactions")

TRANSACTIONS_SQL = (
    "SELECT t.id, t.user_id, t.game_id, g.name AS game_name, t.price, t.status, "
    "t.created_at, t.updated_at, p.payment_method, p.transaction_id_number "
    "FROM transactions t "
    "INNER JOIN games g ON g.id = t.game_id "
    "LEFT JOIN payments p ON p.transaction_id = t.id "
    "WHERE t.user_id = ? "
    "ORDER BY t.created_at DESC, t.id DESC"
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
            "status": row["status"],
            "created_at": format_timestamp(row["created_at"]),
            "updated_at": format_timestamp(row["updated_at"]),
            "payment_method": row["payment_method"],
            "transaction_id_number": row["transaction_id_number"],
        }
        for row in rows
    ]
    return jsonify({"transactions": transactions}), 200
