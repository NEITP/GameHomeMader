"""Authentication endpoints: register, login, logout, and current session lookup."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from server.auth import (
    check_auth_rate_limit,
    generate_token,
    hash_password,
    require_auth,
    revoke_token,
    verify_password,
)
from server.db import is_integrity_error
from server.routes.helpers import (
    error_response,
    get_json_dict,
    serialize_user,
    validate_email,
    validate_name,
    validate_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    limited = check_auth_rate_limit("register")
    if limited is not None:
        return limited

    data, err = get_json_dict()
    if err is not None:
        return err

    name, name_err = validate_name(data.get("name"))
    if name_err:
        return error_response(name_err, 400)

    email, email_err = validate_email(data.get("email"))
    if email_err:
        return error_response(email_err, 400)

    password, password_err = validate_password(data.get("password"))
    if password_err:
        return error_response(password_err, 400)

    pw_hash = hash_password(password)
    db = current_app.extensions["db"]
    try:
        with db.transaction() as conn:
            existing = conn.fetchone("SELECT id FROM users WHERE LOWER(email) = ?", (email,))
            if existing is not None:
                return error_response("Email is already registered", 409)
            user_id = conn.insert_returning_id(
                "INSERT INTO users (name, email, password, token_version) VALUES (?, ?, ?, 1)",
                (name, email, pw_hash),
            )
    except Exception as exc:
        if is_integrity_error(exc):
            return error_response("Email is already registered", 409)
        raise

    token = generate_token(user_id, token_version=1)
    user = {"id": user_id, "name": name, "email": email}
    return jsonify({"token": token, "user": user}), 201


@auth_bp.post("/login")
def login():
    limited = check_auth_rate_limit("login")
    if limited is not None:
        return limited

    data, err = get_json_dict()
    if err is not None:
        return err

    raw_email = data.get("email")
    raw_password = data.get("password")
    if not isinstance(raw_email, str) or not isinstance(raw_password, str):
        return error_response("Email and password are required", 400)

    email = raw_email.strip().lower()
    if not email or not raw_password:
        return error_response("Email and password are required", 400)

    db = current_app.extensions["db"]
    with db.transaction() as conn:
        row = conn.fetchone(
            "SELECT id, name, email, password, token_version FROM users WHERE LOWER(email) = ?",
            (email,),
        )

    if row is None or not verify_password(row["password"], raw_password):
        return error_response("Invalid email or password", 401)

    user = serialize_user(row)
    token = generate_token(user["id"], token_version=int(row.get("token_version", 1)))
    return jsonify({"token": token, "user": user}), 200


@auth_bp.post("/logout")
@require_auth
def logout():
    revoke_token(g.current_token, g.current_user["id"])
    return jsonify({"status": "logged_out"}), 200


@auth_bp.get("/me")
@require_auth
def me():
    return jsonify({"user": g.current_user}), 200
