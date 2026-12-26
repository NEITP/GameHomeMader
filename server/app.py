"""Flask application factory and CLI entrypoint for Games Traders."""

from __future__ import annotations

import threading
import time
from typing import Any, Mapping

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from server.auth import AuthRateLimiter
from server.config import load_config
from server.db import Database
from server.openapi import openapi_bp
from server.routes import (
    auth_bp,
    cart_bp,
    coupons_bp,
    games_bp,
    health_bp,
    library_bp,
    payments_bp,
    reviews_bp,
    transactions_bp,
    users_bp,
    wishlist_bp,
)


def create_app(config: Mapping[str, Any] | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    cfg = load_config(config)

    app = Flask(__name__)
    app.config["SECRET_KEY"] = cfg.SECRET_KEY
    app.config["DATABASE_URL"] = cfg.DATABASE_URL
    app.config["TOKEN_EXPIRES_SECONDS"] = cfg.TOKEN_EXPIRES_SECONDS
    app.config["AUTH_RATE_LIMIT"] = cfg.AUTH_RATE_LIMIT
    app.config["AUTH_RATE_WINDOW_SECONDS"] = cfg.AUTH_RATE_WINDOW_SECONDS
    app.config["FLASK_HOST"] = cfg.FLASK_HOST
    app.config["FLASK_PORT"] = cfg.FLASK_PORT
    app.config["FLASK_DEBUG"] = cfg.FLASK_DEBUG
    app.config["SEED_DEMO_DATA"] = cfg.SEED_DEMO_DATA
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    db = Database(cfg.DATABASE_URL)
    db.init_schema()
    if cfg.SEED_DEMO_DATA:
        db.seed_demo_data()
    app.extensions["db"] = db
    app.extensions["auth_rate_limiter"] = AuthRateLimiter()
    started_at = time.monotonic()
    metrics_lock = threading.Lock()
    http_metrics = {"requests": 0, "errors": 0}

    @app.after_request
    def apply_security_headers(response):
        with metrics_lock:
            http_metrics["requests"] += 1
            if response.status_code >= 500:
                http_metrics["errors"] += 1
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if request.path == "/api/docs":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https://cdn.jsdelivr.net; "
                "connect-src 'self'"
            )
        return response

    for blueprint in (
        health_bp,
        openapi_bp,
        auth_bp,
        users_bp,
        games_bp,
        library_bp,
        wishlist_bp,
        reviews_bp,
        cart_bp,
        coupons_bp,
        payments_bp,
        transactions_bp,
    ):
        app.register_blueprint(blueprint)

    @app.get("/metrics")
    def prometheus_metrics():
        with metrics_lock:
            req_total = http_metrics["requests"]
            err_total = http_metrics["errors"]
        uptime = max(0.0, time.monotonic() - started_at)
        body = "\n".join([
            "# HELP gamestraders_process_uptime_seconds Seconds since server started.",
            "# TYPE gamestraders_process_uptime_seconds gauge",
            f"gamestraders_process_uptime_seconds {uptime:.3f}",
            "# HELP gamestraders_http_requests_total Total HTTP requests handled.",
            "# TYPE gamestraders_http_requests_total counter",
            f"gamestraders_http_requests_total {req_total}",
            "# HELP gamestraders_http_errors_total Total HTTP 5xx responses.",
            "# TYPE gamestraders_http_errors_total counter",
            f"gamestraders_http_errors_total {err_total}",
            "",
        ])
        return Response(body, mimetype="text/plain; version=0.0.4; charset=utf-8")

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        return jsonify({"error": exc.description}), exc.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(_exc: Exception):
        return jsonify({"error": "Internal server error"}), 500

    return app


def main() -> None:
    app = create_app()
    app.run(
        host=app.config["FLASK_HOST"],
        port=app.config["FLASK_PORT"],
        debug=app.config["FLASK_DEBUG"],
    )


if __name__ == "__main__":
    main()
