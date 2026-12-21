"""Game catalog browsing, search, and detail endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from server.auth import optional_auth
from server.db import escape_like
from server.routes.helpers import (
    error_response,
    get_user_game_status,
    parse_bool_param,
    serialize_game,
)

games_bp = Blueprint("games", __name__, url_prefix="/api/games")

BASE_SELECT = (
    "SELECT id, name, genre, description, price, demo_file, images, videos FROM games"
)
SEARCH_CLAUSE = (
    "(LOWER(name) LIKE ? ESCAPE '\\' "
    "OR LOWER(genre) LIKE ? ESCAPE '\\' "
    "OR LOWER(description) LIKE ? ESCAPE '\\')"
)
GENRE_CLAUSE = "LOWER(genre) = ?"


@games_bp.get("")
@optional_auth
def list_games():
    search = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    exclude_owned = parse_bool_param(request.args.get("exclude_owned"))
    user_id = int(g.current_user["id"]) if g.current_user else None

    if search and genre:
        pattern = "%" + escape_like(search.lower()) + "%"
        query = (
            BASE_SELECT
            + " WHERE "
            + SEARCH_CLAUSE
            + " AND "
            + GENRE_CLAUSE
            + " ORDER BY id ASC"
        )
        params = (pattern, pattern, pattern, genre.lower())
    elif search:
        pattern = "%" + escape_like(search.lower()) + "%"
        query = BASE_SELECT + " WHERE " + SEARCH_CLAUSE + " ORDER BY id ASC"
        params = (pattern, pattern, pattern)
    elif genre:
        query = BASE_SELECT + " WHERE " + GENRE_CLAUSE + " ORDER BY id ASC"
        params = (genre.lower(),)
    else:
        query = BASE_SELECT + " ORDER BY id ASC"
        params = ()

    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(query, params)
        owned_ids, cart_ids = get_user_game_status(conn, user_id)

    games = []
    for row in rows:
        game_id = int(row["id"])
        is_owned = game_id in owned_ids
        if exclude_owned and is_owned:
            continue
        games.append(serialize_game(row, owned=is_owned, in_cart=game_id in cart_ids))

    return jsonify({"games": games}), 200


@games_bp.get("/<int:game_id>")
@optional_auth
def get_game(game_id: int):
    user_id = int(g.current_user["id"]) if g.current_user else None
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        row = conn.fetchone(BASE_SELECT + " WHERE id = ?", (game_id,))
        if row is None:
            return error_response("Game not found", 404)
        owned_ids, cart_ids = get_user_game_status(conn, user_id)

    return (
        jsonify(
            {
                "game": serialize_game(
                    row,
                    owned=game_id in owned_ids,
                    in_cart=game_id in cart_ids,
                )
            }
        ),
        200,
    )
