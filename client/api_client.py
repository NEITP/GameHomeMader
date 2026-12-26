"""HTTP client for the Games Traders Flask REST API."""

from __future__ import annotations

import os
from typing import Any

import requests

from client.models import CartItem, CheckoutResult, Game, Transaction, User

DEFAULT_API_BASE_URL = "http://127.0.0.1:5000"
PAYMENT_METHODS = ("Cash", "Credit Card", "PayPal", "Visa")


class ApiError(Exception):
    """Typed error raised when an API request fails or cannot reach the server."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def __str__(self) -> str:
        return self.message


class ApiClient:
    """REST client managing Bearer token authentication and typed responses."""

    def __init__(
        self,
        base_url: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 10.0,
    ) -> None:
        resolved_url = base_url or os.getenv("API_BASE_URL") or DEFAULT_API_BASE_URL
        self.base_url = resolved_url.rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.token: str | None = None
        self.current_user: User | None = None

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        auth_required: bool = False,
    ) -> dict[str, Any]:
        if auth_required and not self.token:
            raise ApiError("Authentication required. Please sign in.", status_code=401)

        headers: dict[str, str] = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        url = f"{self.base_url}{path}"
        try:
            response = self.session.request(
                method=method,
                url=url,
                json=json_body,
                params=params,
                headers=headers,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ApiError(f"Could not connect to server at {self.base_url}: {exc}") from exc

        payload: Any = {}
        if response.content:
            try:
                payload = response.json()
            except ValueError:
                payload = {}

        if response.status_code >= 400:
            if isinstance(payload, dict) and payload.get("error"):
                message = str(payload["error"])
            else:
                message = f"Request failed with status {response.status_code}."
            raise ApiError(message, status_code=response.status_code)

        if not isinstance(payload, dict):
            raise ApiError(
                "Unexpected response format from server.",
                status_code=response.status_code,
            )
        return payload

    def health(self) -> dict[str, Any]:
        """Check backend health and active database engine."""
        return self._request("GET", "/api/health")

    def register(self, name: str, email: str, password: str) -> User:
        """Create a new account and store the issued Bearer token."""
        data = self._request(
            "POST",
            "/api/auth/register",
            json_body={"name": name, "email": email, "password": password},
        )
        token = data.get("token")
        user_data = data.get("user")
        if not token or not isinstance(user_data, dict):
            raise ApiError("Invalid registration response from server.")
        self.token = str(token)
        self.current_user = User.from_dict(user_data)
        return self.current_user

    def login(self, email: str, password: str) -> User:
        """Authenticate an existing account and store the issued Bearer token."""
        data = self._request(
            "POST",
            "/api/auth/login",
            json_body={"email": email, "password": password},
        )
        token = data.get("token")
        user_data = data.get("user")
        if not token or not isinstance(user_data, dict):
            raise ApiError("Invalid login response from server.")
        self.token = str(token)
        self.current_user = User.from_dict(user_data)
        return self.current_user

    def logout(self) -> None:
        """Revoke the server session (best effort) and clear local authentication state."""
        if self.token:
            try:
                self._request("POST", "/api/auth/logout", auth_required=True)
            except ApiError:
                pass
        self.token = None
        self.current_user = None

    def get_me(self) -> User:
        """Fetch the currently authenticated user profile."""
        data = self._request("GET", "/api/auth/me", auth_required=True)
        user_data = data.get("user")
        if not isinstance(user_data, dict):
            raise ApiError("Invalid profile response from server.")
        self.current_user = User.from_dict(user_data)
        return self.current_user

    def update_profile(
        self,
        *,
        name: str | None = None,
        email: str | None = None,
        password: str | None = None,
    ) -> User:
        """Update the authenticated user's profile fields."""
        body: dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if email is not None:
            body["email"] = email
        if password:
            body["password"] = password

        data = self._request("PUT", "/api/users/me", json_body=body, auth_required=True)
        user_data = data.get("user")
        if not isinstance(user_data, dict):
            raise ApiError("Invalid profile update response from server.")
        if data.get("token"):
            self.token = str(data["token"])
        self.current_user = User.from_dict(user_data)
        return self.current_user

    def list_games(
        self,
        *,
        q: str = "",
        genre: str = "",
        exclude_owned: bool = False,
    ) -> list[Game]:
        """List catalog games with optional search, genre, and ownership filters."""
        params: dict[str, str] = {"exclude_owned": "true" if exclude_owned else "false"}
        if q.strip():
            params["q"] = q.strip()
        if genre.strip() and genre.strip().lower() != "all":
            params["genre"] = genre.strip()

        data = self._request("GET", "/api/games", params=params)
        return [Game.from_dict(item) for item in data.get("games", [])]

    def get_game(self, game_id: int) -> Game:
        """Fetch a single game by ID."""
        data = self._request("GET", f"/api/games/{int(game_id)}")
        game_data = data.get("game")
        if not isinstance(game_data, dict):
            raise ApiError("Invalid game response from server.")
        return Game.from_dict(game_data)

    def get_library(self, *, q: str = "") -> list[Game]:
        """List games owned by the authenticated user."""
        params: dict[str, str] = {}
        if q.strip():
            params["q"] = q.strip()
        data = self._request("GET", "/api/library", params=params, auth_required=True)
        return [Game.from_dict(item) for item in data.get("games", [])]

    def get_cart(self) -> tuple[list[CartItem], int]:
        """Fetch the authenticated user's cart items and total price."""
        data = self._request("GET", "/api/cart", auth_required=True)
        items = [CartItem.from_dict(item) for item in data.get("items", [])]
        total = int(data.get("total", sum(item.price for item in items)))
        return items, total

    def add_to_cart(self, game_id: int) -> CartItem:
        """Add a game to the authenticated user's cart."""
        data = self._request(
            "POST",
            "/api/cart",
            json_body={"game_id": int(game_id)},
            auth_required=True,
        )
        item_data = data.get("item")
        if not isinstance(item_data, dict):
            raise ApiError("Invalid cart item response from server.")
        return CartItem.from_dict(item_data)

    def remove_from_cart(self, game_id: int) -> int:
        """Remove a game from the authenticated user's cart."""
        data = self._request("DELETE", f"/api/cart/{int(game_id)}", auth_required=True)
        return int(data.get("removed_game_id", game_id))

    def clear_cart(self) -> int:
        """Remove all pending items from the authenticated user's cart."""
        data = self._request("DELETE", "/api/cart", auth_required=True)
        return int(data.get("cleared_count", 0))

    def checkout(self, payment_method: str) -> CheckoutResult:
        """Complete checkout for all pending items in the user's cart."""
        data = self._request(
            "POST",
            "/api/payments/checkout",
            json_body={"payment_method": payment_method},
            auth_required=True,
        )
        return CheckoutResult.from_dict(data)

    def get_transactions(self) -> list[Transaction]:
        """Fetch transaction history for the authenticated user."""
        data = self._request("GET", "/api/transactions", auth_required=True)
        return [Transaction.from_dict(item) for item in data.get("transactions", [])]
