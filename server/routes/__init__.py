"""Route blueprints for the Games Traders REST API."""

from server.routes.auth import auth_bp
from server.routes.cart import cart_bp
from server.routes.games import games_bp
from server.routes.health import health_bp
from server.routes.library import library_bp
from server.routes.payments import payments_bp
from server.routes.transactions import transactions_bp
from server.routes.users import users_bp

__all__ = [
    "auth_bp",
    "cart_bp",
    "games_bp",
    "health_bp",
    "library_bp",
    "payments_bp",
    "transactions_bp",
    "users_bp",
]
