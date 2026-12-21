"""Health check endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health_check():
    db = current_app.extensions["db"]
    try:
        db.ping()
    except Exception:
        return jsonify({"error": "Database unavailable"}), 503
    return jsonify({"status": "ok", "database": db.db_type}), 200
