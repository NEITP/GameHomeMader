"""OpenAPI 3.1 specification generator and Swagger UI blueprint for Games Traders."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify

openapi_bp = Blueprint("openapi", __name__, url_prefix="/api")

_AUTH = [{"BearerAuth": []}]
_JSON_OBJ = {"content": {"application/json": {"schema": {"type": "object"}}}}


def build_openapi_spec() -> dict:
    """Return the complete OpenAPI 3.1 specification for all Games Traders /api/* routes."""
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Games Traders REST API",
            "version": "1.1.0",
            "description": (
                "Full-stack desktop game store & library REST API with Bearer authentication, "
                "token revocation, rate limiting, wishlists, verified-owner reviews, "
                "atomic checkout with promo coupons, spending analytics, and Markdown receipts."
            ),
        },
        "tags": [
            {"name": "Health", "description": "Service and database health checks."},
            {"name": "Auth", "description": "Registration, login, token revocation, and session."},
            {"name": "Users", "description": "Profile management and spending analytics."},
            {"name": "Games", "description": "Catalog search, filtering, sorting, and detail."},
            {"name": "Library", "description": "Owned titles for the authenticated player."},
            {"name": "Wishlist", "description": "Saved games and move-to-cart actions."},
            {"name": "Reviews", "description": "Verified-owner ratings and reviews."},
            {"name": "Cart", "description": "Persistent shopping cart backed by pending orders."},
            {"name": "Coupons", "description": "Active promo codes and cart discount quotes."},
            {"name": "Payments", "description": "Atomic checkout with optional promo coupon."},
            {"name": "Transactions", "description": "Order history and receipt exports."},
        ],
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "itsdangerous-signed-token",
                }
            }
        },
        "paths": {
            "/api/health": {
                "get": {
                    "tags": ["Health"],
                    "summary": "Check API and database connectivity",
                    "responses": {"200": {"description": "Healthy", **_JSON_OBJ}},
                }
            },
            "/api/auth/register": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Register a new player account and issue a Bearer token",
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {
                        "201": {"description": "Account created"},
                        "400": {"description": "Validation error"},
                        "409": {"description": "Email already registered"},
                        "429": {"description": "Rate limit exceeded"},
                    },
                }
            },
            "/api/auth/login": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Authenticate credentials and issue a Bearer token",
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {
                        "200": {"description": "Authenticated"},
                        "401": {"description": "Invalid credentials"},
                        "429": {"description": "Rate limit exceeded"},
                    },
                }
            },
            "/api/auth/logout": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Revoke the active Bearer token server-side",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Logged out"}},
                }
            },
            "/api/auth/me": {
                "get": {
                    "tags": ["Auth"],
                    "summary": "Return the currently authenticated user",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Current user profile"}},
                }
            },
            "/api/users/me": {
                "put": {
                    "tags": ["Users"],
                    "summary": "Update profile fields and rotate tokens on password change",
                    "security": _AUTH,
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {
                        "200": {"description": "Updated profile (includes fresh token if pw set)"},
                        "409": {"description": "Email already in use"},
                    },
                }
            },
            "/api/users/me/stats": {
                "get": {
                    "tags": ["Users"],
                    "summary": "Return spending analytics, counts, and favorite genre",
                    "security": _AUTH,
                    "responses": {"200": {"description": "User statistics"}},
                }
            },
            "/api/games": {
                "get": {
                    "tags": ["Games"],
                    "summary": "List games with search, genre, price range, sort, and pagination",
                    "parameters": [
                        {"name": "q", "in": "query", "schema": {"type": "string"}},
                        {"name": "genre", "in": "query", "schema": {"type": "string"}},
                        {"name": "exclude_owned", "in": "query", "schema": {"type": "boolean"}},
                        {"name": "sort", "in": "query", "schema": {"type": "string"}},
                        {"name": "min_price", "in": "query", "schema": {"type": "integer"}},
                        {"name": "max_price", "in": "query", "schema": {"type": "integer"}},
                        {"name": "page", "in": "query", "schema": {"type": "integer"}},
                        {"name": "per_page", "in": "query", "schema": {"type": "integer"}},
                    ],
                    "responses": {"200": {"description": "Matching games and total count"}},
                }
            },
            "/api/games/{game_id}": {
                "get": {
                    "tags": ["Games"],
                    "summary": "Fetch full game detail including rating and wishlist flags",
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {
                        "200": {"description": "Game details"},
                        "404": {"description": "Game not found"},
                    },
                }
            },
            "/api/library": {
                "get": {
                    "tags": ["Library"],
                    "summary": "List games owned by the authenticated player",
                    "security": _AUTH,
                    "parameters": [{"name": "q", "in": "query", "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Owned games"}},
                }
            },
            "/api/wishlist": {
                "get": {
                    "tags": ["Wishlist"],
                    "summary": "List games saved in the user's wishlist",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Wishlist items"}},
                },
                "post": {
                    "tags": ["Wishlist"],
                    "summary": "Add an unowned game to the user's wishlist",
                    "security": _AUTH,
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {"201": {"description": "Added to wishlist"}},
                },
            },
            "/api/wishlist/{game_id}": {
                "delete": {
                    "tags": ["Wishlist"],
                    "summary": "Remove a game from the user's wishlist",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {"200": {"description": "Removed from wishlist"}},
                }
            },
            "/api/wishlist/{game_id}/move-to-cart": {
                "post": {
                    "tags": ["Wishlist"],
                    "summary": "Atomically move a wishlisted game to the cart",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {"201": {"description": "Moved to cart"}},
                }
            },
            "/api/games/{game_id}/reviews": {
                "get": {
                    "tags": ["Reviews"],
                    "summary": "List community reviews and average rating for a game",
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {"200": {"description": "Reviews list and aggregate rating"}},
                },
                "post": {
                    "tags": ["Reviews"],
                    "summary": "Create or update a verified-owner review for a game",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {
                        "201": {"description": "Review created"},
                        "200": {"description": "Review updated"},
                        "403": {"description": "Game must be owned first"},
                    },
                },
            },
            "/api/games/{game_id}/reviews/me": {
                "delete": {
                    "tags": ["Reviews"],
                    "summary": "Delete the authenticated user's review for a game",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {"200": {"description": "Review deleted"}},
                }
            },
            "/api/cart": {
                "get": {
                    "tags": ["Cart"],
                    "summary": "List pending cart items and subtotal",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Cart items and total"}},
                },
                "post": {
                    "tags": ["Cart"],
                    "summary": "Add an unowned game to the cart",
                    "security": _AUTH,
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {"201": {"description": "Added to cart"}},
                },
                "delete": {
                    "tags": ["Cart"],
                    "summary": "Clear all pending items from the cart",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Cart cleared"}},
                },
            },
            "/api/cart/{game_id}": {
                "delete": {
                    "tags": ["Cart"],
                    "summary": "Remove a single game from the cart",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "game_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        }
                    ],
                    "responses": {"200": {"description": "Removed from cart"}},
                }
            },
            "/api/coupons": {
                "get": {
                    "tags": ["Coupons"],
                    "summary": "List active, non-expired public promo codes",
                    "responses": {"200": {"description": "Active coupons"}},
                }
            },
            "/api/coupons/validate": {
                "post": {
                    "tags": ["Coupons"],
                    "summary": "Validate a promo code against the user's cart subtotal",
                    "security": _AUTH,
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {
                        "200": {"description": "Discount quote"},
                        "400": {"description": "Expired, inactive, or minimum not met"},
                        "409": {"description": "Already redeemed or usage limit reached"},
                    },
                }
            },
            "/api/payments/checkout": {
                "post": {
                    "tags": ["Payments"],
                    "summary": "Complete atomic checkout with optional promo coupon",
                    "security": _AUTH,
                    "requestBody": {"required": True, **_JSON_OBJ},
                    "responses": {"201": {"description": "Checkout completed"}},
                }
            },
            "/api/transactions": {
                "get": {
                    "tags": ["Transactions"],
                    "summary": "List transaction history for the authenticated player",
                    "security": _AUTH,
                    "responses": {"200": {"description": "Transactions list"}},
                }
            },
            "/api/transactions/{tx_id}/receipt": {
                "get": {
                    "tags": ["Transactions"],
                    "summary": "Download a completed order receipt in JSON or Markdown",
                    "security": _AUTH,
                    "parameters": [
                        {
                            "name": "tx_id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "integer"},
                        },
                        {
                            "name": "format",
                            "in": "query",
                            "schema": {"type": "string", "enum": ["json", "markdown"]},
                        },
                    ],
                    "responses": {
                        "200": {"description": "Receipt payload"},
                        "404": {"description": "Completed transaction not found"},
                    },
                }
            },
        },
    }


SWAGGER_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Games Traders API Docs</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({ url: '/api/openapi.json', dom_id: '#swagger-ui' });
  </script>
</body>
</html>
"""


@openapi_bp.get("/openapi.json")
def openapi_json():
    return jsonify(build_openapi_spec()), 200


@openapi_bp.get("/docs")
def swagger_ui():
    return Response(SWAGGER_HTML, mimetype="text/html")
