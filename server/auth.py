"""Password hashing, signed Bearer token helpers, and route auth decorators."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

TOKEN_SALT = "gamestraders-auth-token"


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug's default salted hash algorithm."""
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against a stored Werkzeug hash."""
    return check_password_hash(password_hash, password)


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)


def generate_token(user_id: int) -> str:
    """Create a signed, expiring Bearer token for the given user ID."""
    return _get_serializer().dumps({"user_id": int(user_id)})


def verify_token(token: str) -> int | None:
    """Return the authenticated user ID if the token signature and age are valid."""
    max_age = int(current_app.config["TOKEN_EXPIRES_SECONDS"])
    try:
        payload = _get_serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    user_id = payload.get("user_id") if isinstance(payload, dict) else None
    if type(user_id) is not int or user_id <= 0:
        return None
    return user_id


def _extract_bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        return None
    return parts[1]


def _load_current_user_from_header() -> dict[str, Any] | None:
    token = _extract_bearer_token()
    if not token:
        return None
    user_id = verify_token(token)
    if user_id is None:
        return None
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        row = conn.fetchone(
            "SELECT id, name, email FROM users WHERE id = ?",
            (user_id,),
        )
    if row is None:
        return None
    return {"id": int(row["id"]), "name": row["name"], "email": row["email"]}


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Protect a route so it requires a valid Bearer token."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = _load_current_user_from_header()
        if user is None:
            return jsonify({"error": "Authentication required"}), 401
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def optional_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Populate `g.current_user` when a valid Bearer token is present, otherwise None."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        g.current_user = _load_current_user_from_header()
        return fn(*args, **kwargs)

    return wrapper
