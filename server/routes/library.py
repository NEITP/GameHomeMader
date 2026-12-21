"""User's owned games library endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from server.auth import require_auth
from server.db import escape_like
from server.routes.helpers import serialize_game

library_bp = Blueprint("library", __name__, url_prefix="/api/library")

LIBRARY_SQL = (
    "SELECT DISTINCT g.id, g.name, g.genre, g.description, g.price, "
    "g.demo_file, g.images, g.videos "
    "FROM games g "
    "INNER JOIN transactions t ON t.game_id = g.id "
    "WHERE t.user_id = ? AND t.status = 'completed' "
    "ORDER BY g.id ASC"
)

LIBRARY_SEARCH_SQL = (
    "SELECT DISTINCT g.id, g.name, g.genre, g.description, g.price, "
    "g.demo_file, g.images, g.videos "
    "FROM games g "
    "INNER JOIN transactions t ON t.game_id = g.id "
    "WHERE t.user_id = ? AND t.status = 'completed' "
    "AND (LOWER(g.name) LIKE ? ESCAPE '\\' "
    "OR LOWER(g.genre) LIKE ? ESCAPE '\\' "
    "OR LOWER(g.description) LIKE ? ESCAPE '\\') "
    "ORDER BY g.id ASC"
)


@library_bp.get("")
@require_auth
def get_library():
    user_id = int(g.current_user["id"])
    search = request.args.get("q", "").strip()

    db = current_app.extensions["db"]
    with db.transaction() as conn:
        if search:
            pattern = "%" + escape_like(search.lower()) + "%"
            rows = conn.fetchall(LIBRARY_SEARCH_SQL, (user_id, pattern, pattern, pattern))
        else:
            rows = conn.fetchall(LIBRARY_SQL, (user_id,))

    games = [serialize_game(row, owned=True, in_cart=False) for row in rows]
    return jsonify({"games": games}), 200
