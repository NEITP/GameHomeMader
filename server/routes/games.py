"""Game catalog browsing, search, sorting, filtering, and detail endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from server.auth import optional_auth
from server.db import escape_like
from server.routes.helpers import (
    error_response,
    get_games_rating_stats,
    get_user_game_status,
    get_user_wishlist_ids,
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
ALLOWED_SORTS = {"id_asc", "price_asc", "price_desc", "name_asc", "rating_desc"}


def _parse_int_param(name: str, raw: str | None) -> tuple[int | None, str | None]:
    if raw is None or not raw.strip():
        return None, None
    try:
        value = int(raw.strip())
    except ValueError:
        return None, f"{name} must be an integer"
    if value < 0:
        return None, f"{name} must be non-negative"
    return value, None


@games_bp.get("")
@optional_auth
def list_games():
    search = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    sort = request.args.get("sort", "id_asc").strip().lower() or "id_asc"
    exclude_owned = parse_bool_param(request.args.get("exclude_owned"))
    user_id = int(g.current_user["id"]) if g.current_user else None

    if sort not in ALLOWED_SORTS:
        return error_response(f"Invalid sort option: {sort}", 400)

    min_price, err = _parse_int_param("min_price", request.args.get("min_price"))
    if err:
        return error_response(err, 400)
    max_price, err = _parse_int_param("max_price", request.args.get("max_price"))
    if err:
        return error_response(err, 400)
    if min_price is not None and max_price is not None and min_price > max_price:
        return error_response("min_price cannot exceed max_price", 400)

    page_raw = request.args.get("page")
    per_page_raw = request.args.get("per_page")
    page, err = _parse_int_param("page", page_raw)
    if err:
        return error_response(err, 400)
    per_page, err = _parse_int_param("per_page", per_page_raw)
    if err:
        return error_response(err, 400)
    if (page is not None and page < 1) or (per_page is not None and per_page < 1):
        return error_response("page and per_page must be >= 1", 400)

    clauses: list[str] = []
    params: list[object] = []
    if search:
        pattern = "%" + escape_like(search.lower()) + "%"
        clauses.append(SEARCH_CLAUSE)
        params.extend([pattern, pattern, pattern])
    if genre:
        clauses.append(GENRE_CLAUSE)
        params.append(genre.lower())
    if min_price is not None:
        clauses.append("price >= ?")
        params.append(min_price)
    if max_price is not None:
        clauses.append("price <= ?")
        params.append(max_price)

    query = BASE_SELECT
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id ASC"

    db = current_app.extensions["db"]
    with db.transaction() as conn:
        rows = conn.fetchall(query, params)
        owned_ids, cart_ids = get_user_game_status(conn, user_id)
        wishlisted_ids = get_user_wishlist_ids(conn, user_id)
        rating_stats = get_games_rating_stats(conn)

    games = []
    for row in rows:
        game_id = int(row["id"])
        is_owned = game_id in owned_ids
        if exclude_owned and is_owned:
            continue
        avg_r, rev_cnt = rating_stats.get(game_id, (None, 0))
        games.append(
            serialize_game(
                row,
                owned=is_owned,
                in_cart=game_id in cart_ids,
                wishlisted=game_id in wishlisted_ids,
                average_rating=avg_r,
                review_count=rev_cnt,
            )
        )

    if sort == "price_asc":
        games.sort(key=lambda item: (item["price"], item["id"]))
    elif sort == "price_desc":
        games.sort(key=lambda item: (-item["price"], item["id"]))
    elif sort == "name_asc":
        games.sort(key=lambda item: (item["name"].lower(), item["id"]))
    elif sort == "rating_desc":
        games.sort(
            key=lambda item: (
                -(item["average_rating"] if item["average_rating"] is not None else -1.0),
                -item["review_count"],
                item["id"],
            )
        )

    total = len(games)
    payload: dict[str, object] = {"games": games, "total": total}
    if page is not None or per_page is not None:
        p = page or 1
        pp = min(per_page or 12, 100)
        start = (p - 1) * pp
        payload["games"] = games[start : start + pp]
        payload["page"] = p
        payload["per_page"] = pp

    return jsonify(payload), 200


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
        wishlisted_ids = get_user_wishlist_ids(conn, user_id)
        rating_stats = get_games_rating_stats(conn)

    avg_r, rev_cnt = rating_stats.get(game_id, (None, 0))
    return (
        jsonify(
            {
                "game": serialize_game(
                    row,
                    owned=game_id in owned_ids,
                    in_cart=game_id in cart_ids,
                    wishlisted=game_id in wishlisted_ids,
                    average_rating=avg_r,
                    review_count=rev_cnt,
                )
            }
        ),
        200,
    )
