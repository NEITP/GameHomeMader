"""Password hashing, Bearer tokens, revocation, rate limiting, and auth decorators."""

from __future__ import annotations

import hashlib
import math
import threading
import time
import uuid
from functools import wraps
from typing import Any, Callable

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from server.db import is_integrity_error, utc_now_str

TOKEN_SALT = "gamestraders-auth-token"


class AuthRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (client_ip, scope)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[tuple[str, str], list[float]] = {}

    def check_and_record(
        self,
        client_ip: str,
        scope: str,
        limit: int,
        window_seconds: int,
    ) -> int | None:
        """Return Retry-After seconds if rate-limited, otherwise record attempt and return None."""
        if limit <= 0 or window_seconds <= 0:
            return None
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (client_ip or "unknown", scope)
        with self._lock:
            stale_keys = [
                k for k, stamps in self._events.items() if not stamps or stamps[-1] <= cutoff
            ]
            for stale_key in stale_keys:
                del self._events[stale_key]

            stamps = [t for t in self._events.get(key, []) if t > cutoff]
            if len(stamps) >= limit:
                retry_after = max(1, int(math.ceil(window_seconds - (now - stamps[0]))))
                self._events[key] = stamps
                return retry_after
            stamps.append(now)
            self._events[key] = stamps
            return None

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug's default salted hash algorithm."""
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against a stored Werkzeug hash."""
    return check_password_hash(password_hash, password)


def token_hash(token: str) -> str:
    """Return canonical SHA-256 hex digest for storing revoked tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)


def generate_token(user_id: int, token_version: int = 1) -> str:
    """Create a signed, expiring, uniquely identified Bearer token."""
    return _get_serializer().dumps(
        {"user_id": int(user_id), "tv": int(token_version), "jti": uuid.uuid4().hex}
    )


def verify_token_payload(token: str) -> tuple[int, int] | None:
    """Return (user_id, token_version) when token signature and age are valid."""
    max_age = int(current_app.config["TOKEN_EXPIRES_SECONDS"])
    try:
        payload = _get_serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict):
        return None
    user_id = payload.get("user_id")
    token_version = payload.get("tv", 1)
    if type(user_id) is not int or user_id <= 0:
        return None
    if type(token_version) is not int or token_version <= 0:
        return None
    return user_id, token_version


def verify_token(token: str) -> int | None:
    """Return the authenticated user ID if the token signature and age are valid."""
    parsed = verify_token_payload(token)
    return parsed[0] if parsed is not None else None


def revoke_token(token: str, user_id: int) -> None:
    """Persist a token hash in revoked_tokens so subsequent requests receive 401."""
    digest = token_hash(token)
    db = current_app.extensions["db"]
    try:
        with db.transaction() as conn:
            conn.execute_rowcount(
                "INSERT INTO revoked_tokens (token_hash, user_id, revoked_at) VALUES (?, ?, ?)",
                (digest, int(user_id), utc_now_str()),
            )
    except Exception as exc:
        if not is_integrity_error(exc):
            raise


def _extract_bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        return None
    return parts[1]


def _load_current_user_from_header() -> tuple[dict[str, Any], str] | tuple[None, None]:
    token = _extract_bearer_token()
    if not token:
        return None, None
    parsed = verify_token_payload(token)
    if parsed is None:
        return None, None
    user_id, token_version = parsed
    digest = token_hash(token)
    db = current_app.extensions["db"]
    with db.transaction() as conn:
        revoked = conn.fetchone(
            "SELECT token_hash FROM revoked_tokens WHERE token_hash = ?",
            (digest,),
        )
        if revoked is not None:
            return None, None
        row = conn.fetchone(
            "SELECT id, name, email, token_version FROM users WHERE id = ?",
            (user_id,),
        )
    if row is None or int(row.get("token_version", 1)) != token_version:
        return None, None
    return {"id": int(row["id"]), "name": row["name"], "email": row["email"]}, token


def check_auth_rate_limit(scope: str):
    """Return a 429 response tuple if the caller exceeded the auth rate limit."""
    limiter: AuthRateLimiter | None = current_app.extensions.get("auth_rate_limiter")
    if limiter is None:
        return None
    client_ip = request.remote_addr or "unknown"
    retry_after = limiter.check_and_record(
        client_ip,
        scope,
        int(current_app.config.get("AUTH_RATE_LIMIT", 20)),
        int(current_app.config.get("AUTH_RATE_WINDOW_SECONDS", 60)),
    )
    if retry_after is None:
        return None
    resp = jsonify({"error": "Too many attempts. Please try again later."})
    resp.status_code = 429
    resp.headers["Retry-After"] = str(retry_after)
    return resp


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Protect a route so it requires a valid, non-revoked Bearer token."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user, token = _load_current_user_from_header()
        if user is None:
            return jsonify({"error": "Authentication required"}), 401
        g.current_user = user
        g.current_token = token
        return fn(*args, **kwargs)

    return wrapper


def optional_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Populate `g.current_user` when a valid Bearer token is present, otherwise None."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user, token = _load_current_user_from_header()
        g.current_user = user
        g.current_token = token
        return fn(*args, **kwargs)

    return wrapper
