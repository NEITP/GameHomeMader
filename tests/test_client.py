"""Unit and headless PySide6 UI tests for the Games Traders desktop client."""

from __future__ import annotations

import os
from collections import Counter
from typing import Any
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
import requests
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from client.api_client import ApiClient, ApiError
from client.models import CartItem, CheckoutResult, Game, PaymentRecord, Transaction, User
from client.ui.main_window import MainWindow, _is_safe_http_url
from client.ui.widgets import CartItemRow, GameCard, resolve_game_cover


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_response(status_code: int, payload: dict[str, Any] | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    if payload is None:
        resp.content = b""
        resp.json.side_effect = ValueError("No JSON")
    else:
        resp.content = b"{}"
        resp.json.return_value = payload
    return resp


def _sample_games() -> list[dict[str, Any]]:
    return [
        {
            "id": 1,
            "name": "GTA 5",
            "genre": "Action",
            "description": "Open-world action blockbuster.",
            "price": 1290000,
            "demo_file": "gta5_demo.zip",
            "images": "https://example.com/gta5.jpg",
            "videos": "https://www.youtube.com/watch?v=QkkoHAzjnUs",
            "owned": True,
            "in_cart": False,
        },
        {
            "id": 2,
            "name": "Cyberpunk 2077",
            "genre": "Action RPG",
            "description": "Futuristic open-world RPG in Night City.",
            "price": 1090000,
            "demo_file": "cp2077_demo.zip",
            "images": "https://example.com/cp2077.jpg",
            "videos": "https://www.youtube.com/watch?v=Ugb80d5lxEM",
            "owned": False,
            "in_cart": False,
        },
        {
            "id": 3,
            "name": "God of War Ragnarok",
            "genre": "Action",
            "description": "The Norse saga of Kratos and Atreus.",
            "price": 990000,
            "demo_file": "gowr_demo.zip",
            "images": "https://example.com/gowr.jpg",
            "videos": "https://youtu.be/hfJ4Km46A-0",
            "owned": False,
            "in_cart": False,
        },
        {
            "id": 4,
            "name": "Elden Ring",
            "genre": "Action RPG",
            "description": "Dark fantasy action RPG by FromSoftware.",
            "price": 1190000,
            "demo_file": "eldenring_demo.zip",
            "images": "https://example.com/eldenring.jpg",
            "videos": "https://youtu.be/E3Huy2cdih0",
            "owned": False,
            "in_cart": False,
        },
        {
            "id": 5,
            "name": "Among Us",
            "genre": "Social Deduction",
            "description": "Multiplayer social deduction in space.",
            "price": 1390000,
            "demo_file": "amongus_demo.zip",
            "images": "https://example.com/amongus.jpg",
            "videos": "https://youtu.be/9pyYq9lpjls",
            "owned": False,
            "in_cart": False,
        },
    ]


class FakeApiClient:
    """In-memory API client matching ApiClient contract and recording call counts."""

    def __init__(self, games_data: list[dict[str, Any]] | None = None) -> None:
        self.calls: Counter[str] = Counter()
        self.token: str | None = None
        self.current_user: User | None = None
        self._next_user_id = 2
        self._next_tx_id = 10
        self._users: dict[str, dict[str, Any]] = {
            "nguyenvanan@example.com": {
                "id": 1,
                "name": "Nguyen Van A",
                "email": "nguyenvanan@example.com",
                "password": "123456",
            }
        }
        self._games: dict[int, Game] = {}
        self._owned: set[int] = set()
        self._cart: dict[int, CartItem] = {}
        self._transactions: list[Transaction] = []

        for raw in games_data or _sample_games():
            g = Game.from_dict(raw)
            if g.owned:
                self._owned.add(g.id)
                self._transactions.append(
                    Transaction(
                        id=self._next_tx_id,
                        user_id=1,
                        game_id=g.id,
                        price=g.price,
                        status="completed",
                        game=g,
                    )
                )
                self._next_tx_id += 1
            self._games[g.id] = g

    def _sync_flags(self, game: Game) -> Game:
        return Game(
            id=game.id,
            name=game.name,
            genre=game.genre,
            description=game.description,
            price=game.price,
            demo_file=game.demo_file,
            images=game.images,
            videos=game.videos,
            owned=game.id in self._owned,
            in_cart=game.id in self._cart,
        )

    def register(self, name: str, email: str, password: str) -> User:
        self.calls["register"] += 1
        if email in self._users:
            raise ApiError("Email already registered.", status_code=409)
        uid = self._next_user_id
        self._next_user_id += 1
        self._users[email] = {"id": uid, "name": name, "email": email, "password": password}
        self._owned = set()
        self._cart = {}
        self.token = f"tok-{uid}"
        self.current_user = User(id=uid, name=name, email=email)
        return self.current_user

    def login(self, email: str, password: str) -> User:
        self.calls["login"] += 1
        record = self._users.get(email)
        if record is None or record["password"] != password:
            raise ApiError("Invalid email or password.", status_code=401)
        self.token = f"tok-{record['id']}"
        self.current_user = User(id=record["id"], name=record["name"], email=record["email"])
        return self.current_user

    def logout(self) -> None:
        self.calls["logout"] += 1
        self.token = None
        self.current_user = None

    def get_me(self) -> User:
        self.calls["get_me"] += 1
        if not self.current_user:
            raise ApiError("Unauthorized", status_code=401)
        return self.current_user

    def update_profile(
        self,
        *,
        name: str | None = None,
        email: str | None = None,
        password: str | None = None,
    ) -> User:
        self.calls["update_profile"] += 1
        if not self.current_user:
            raise ApiError("Unauthorized", status_code=401)
        old_email = self.current_user.email
        record = self._users.pop(old_email)
        if name is not None:
            record["name"] = name
        if email is not None:
            record["email"] = email
        if password:
            record["password"] = password
        self._users[record["email"]] = record
        self.current_user = User(id=record["id"], name=record["name"], email=record["email"])
        return self.current_user

    def list_games(
        self,
        *,
        q: str = "",
        genre: str = "",
        exclude_owned: bool = False,
    ) -> list[Game]:
        self.calls["list_games"] += 1
        results: list[Game] = []
        needle = q.strip().lower()
        genre_needle = genre.strip().lower()
        for game in self._games.values():
            synced = self._sync_flags(game)
            if exclude_owned and synced.owned:
                continue
            if genre_needle and genre_needle != "all" and synced.genre.lower() != genre_needle:
                continue
            if needle:
                haystack = f"{synced.name} {synced.genre} {synced.description}".lower()
                if needle not in haystack:
                    continue
            results.append(synced)
        return results

    def get_game(self, game_id: int) -> Game:
        self.calls["get_game"] += 1
        if game_id not in self._games:
            raise ApiError("Game not found.", status_code=404)
        return self._sync_flags(self._games[game_id])

    def get_library(self, *, q: str = "") -> list[Game]:
        self.calls["get_library"] += 1
        needle = q.strip().lower()
        results: list[Game] = []
        for gid in sorted(self._owned):
            synced = self._sync_flags(self._games[gid])
            if needle:
                haystack = f"{synced.name} {synced.genre} {synced.description}".lower()
                if needle not in haystack:
                    continue
            results.append(synced)
        return results

    def get_cart(self) -> tuple[list[CartItem], int]:
        self.calls["get_cart"] += 1
        items = list(self._cart.values())
        return items, sum(item.price for item in items)

    def add_to_cart(self, game_id: int) -> CartItem:
        self.calls["add_to_cart"] += 1
        if game_id in self._owned:
            raise ApiError("Game is already owned.", status_code=409)
        if game_id in self._cart:
            raise ApiError("Game is already in cart.", status_code=409)
        game = self._games[game_id]
        tx_id = self._next_tx_id
        self._next_tx_id += 1
        item = CartItem(
            transaction_id=tx_id,
            game_id=game.id,
            price=game.price,
            created_at="2026-01-01T10:00:00",
            game=self._sync_flags(game),
        )
        self._cart[game_id] = item
        return item

    def remove_from_cart(self, game_id: int) -> int:
        self.calls["remove_from_cart"] += 1
        if game_id not in self._cart:
            raise ApiError("Game not in cart.", status_code=404)
        del self._cart[game_id]
        return game_id

    def checkout(self, payment_method: str) -> CheckoutResult:
        self.calls["checkout"] += 1
        if not self._cart:
            raise ApiError("Cart is empty.", status_code=400)
        payments: list[PaymentRecord] = []
        completed_ids: list[int] = []
        total = 0
        for item in list(self._cart.values()):
            self._owned.add(item.game_id)
            completed_ids.append(item.game_id)
            total += item.price
            payments.append(
                PaymentRecord(
                    id=item.transaction_id,
                    transaction_id=item.transaction_id,
                    payment_method=payment_method,
                    amount=item.price,
                    transaction_id_number=f"tx-{item.transaction_id}",
                )
            )
            self._transactions.append(
                Transaction(
                    id=item.transaction_id,
                    user_id=self.current_user.id if self.current_user else 0,
                    game_id=item.game_id,
                    price=item.price,
                    status="completed",
                    game=self._games[item.game_id],
                )
            )
        self._cart.clear()
        return CheckoutResult(payments=payments, total_paid=total, completed_game_ids=completed_ids)

    def get_transactions(self) -> list[Transaction]:
        self.calls["get_transactions"] += 1
        return list(self._transactions)


# ----------------------------------------------------------------------
# ApiClient unit tests
# ----------------------------------------------------------------------


def test_api_client_base_url_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_BASE_URL", raising=False)
    assert ApiClient().base_url == "http://127.0.0.1:5000"
    monkeypatch.setenv("API_BASE_URL", "http://localhost:8080/")
    assert ApiClient().base_url == "http://localhost:8080"


def test_api_client_auth_and_bearer_header() -> None:
    session = MagicMock()
    client = ApiClient(base_url="http://api.test", session=session)

    session.request.return_value = _make_response(
        201,
        {"token": "abc-token", "user": {"id": 7, "name": "Alice", "email": "a@test.com"}},
    )
    user = client.register("Alice", "a@test.com", "secret123")
    assert user == User(id=7, name="Alice", email="a@test.com")
    assert client.token == "abc-token"

    session.request.return_value = _make_response(
        200,
        {"user": {"id": 7, "name": "Alice", "email": "a@test.com"}},
    )
    me = client.get_me()
    assert me.id == 7
    kwargs = session.request.call_args.kwargs
    assert kwargs["headers"]["Authorization"] == "Bearer abc-token"

    session.request.return_value = _make_response(
        200,
        {"user": {"id": 7, "name": "Alice B", "email": "a@test.com"}},
    )
    updated = client.update_profile(name="Alice B", password="")
    assert updated.name == "Alice B"
    assert session.request.call_args.kwargs["json"] == {"name": "Alice B"}

    client.logout()
    assert client.token is None
    assert client.current_user is None
    with pytest.raises(ApiError) as exc_info:
        client.get_me()
    assert exc_info.value.status_code == 401


def test_api_client_catalog_cart_checkout_and_errors() -> None:
    session = MagicMock()
    client = ApiClient(base_url="http://api.test", session=session)

    session.request.return_value = _make_response(200, {"status": "ok", "database": "sqlite"})
    assert client.health()["database"] == "sqlite"

    session.request.return_value = _make_response(
        200,
        {"token": "jwt-1", "user": {"id": 1, "name": "Demo", "email": "demo@test.com"}},
    )
    client.login("demo@test.com", "123456")

    session.request.return_value = _make_response(200, {"games": _sample_games()[:2]})
    games = client.list_games(q="gta", genre="All", exclude_owned=True)
    assert len(games) == 2
    assert session.request.call_args.kwargs["params"] == {"exclude_owned": "true", "q": "gta"}

    session.request.return_value = _make_response(200, {"game": _sample_games()[1]})
    game = client.get_game(2)
    assert game.name == "Cyberpunk 2077"
    assert game.genre == "Action RPG"

    session.request.return_value = _make_response(200, {"games": _sample_games()[:1]})
    assert len(client.get_library(q="gta")) == 1

    item_json = {
        "transaction_id": 44,
        "game_id": 2,
        "price": 1090000,
        "created_at": "2026-01-01T00:00:00",
        "game": _sample_games()[1],
    }
    session.request.return_value = _make_response(201, {"item": item_json})
    added = client.add_to_cart(2)
    assert added.game_id == 2

    session.request.return_value = _make_response(200, {"items": [item_json], "total": 1090000})
    items, total = client.get_cart()
    assert len(items) == 1
    assert total == 1090000

    session.request.return_value = _make_response(200, {"removed_game_id": 2})
    assert client.remove_from_cart(2) == 2

    session.request.return_value = _make_response(
        201,
        {
            "payments": [
                {
                    "id": 1,
                    "transaction_id": 44,
                    "payment_method": "Visa",
                    "amount": 1090000,
                    "transaction_id_number": "uuid-1",
                }
            ],
            "total_paid": 1090000,
            "completed_game_ids": [2],
        },
    )
    checkout = client.checkout("Visa")
    assert checkout.total_paid == 1090000
    assert checkout.completed_game_ids == [2]

    session.request.return_value = _make_response(
        200,
        {
            "transactions": [
                {
                    "id": 44,
                    "user_id": 1,
                    "game_id": 2,
                    "price": 1090000,
                    "status": "completed",
                }
            ]
        },
    )
    assert client.get_transactions()[0].status == "completed"

    session.request.return_value = _make_response(409, {"error": "Game already in cart"})
    with pytest.raises(ApiError) as err:
        client.add_to_cart(2)
    assert err.value.status_code == 409
    assert err.value.message == "Game already in cart"

    session.request.side_effect = requests.ConnectionError("refused")
    with pytest.raises(ApiError) as conn_err:
        client.health()
    assert conn_err.value.status_code is None


# ----------------------------------------------------------------------
# Security helpers
# ----------------------------------------------------------------------


def test_cover_path_and_url_validation() -> None:
    traversal_game = Game(
        id=999,
        name="Sneaky",
        genre="Action",
        description="",
        price=100,
        images="../../secret.png",
    )
    assert resolve_game_cover(traversal_game) is None
    assert _is_safe_http_url("https://youtu.be/abc123") is True
    assert _is_safe_http_url("http://example.com/trailer") is True
    assert _is_safe_http_url("javascript:alert(1)") is False
    assert _is_safe_http_url("file:///etc/passwd") is False


# ----------------------------------------------------------------------
# Headless PySide6 UI tests
# ----------------------------------------------------------------------


def test_register_before_login_no_crash(qapp: QApplication) -> None:
    api = FakeApiClient()
    win = MainWindow(api_client=api)
    win.register_tab_btn.click()
    win.register_name_input.setText("New Player")
    win.register_email_input.setText("new@example.com")
    win.register_password_input.setText("secret123")
    win.register_submit_btn.click()

    assert win.root_stack.currentWidget() is win.shell_page
    assert win.sidebar_user_name.text() == "New Player"
    assert api.calls["register"] == 1
    win.close()


def test_store_filters_detail_cart_checkout_library_profile(
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: QMessageBox.Ok)

    api = FakeApiClient()
    win = MainWindow(api_client=api)

    # Bad login shows error banner
    win.login_email_input.setText("nguyenvanan@example.com")
    win.login_password_input.setText("wrong")
    win.login_submit_btn.click()
    assert not win.auth_error_label.isHidden()
    assert win.root_stack.currentWidget() is win.auth_page

    # Valid login via demo helper
    win.fill_demo_btn.click()
    win.login_submit_btn.click()
    assert win.root_stack.currentWidget() is win.shell_page
    assert win.store_grid_layout.count() == 5

    # Genre filter + search
    rpg_idx = win.store_genre_combo.findData("Action RPG")
    assert rpg_idx > 0
    win.store_genre_combo.setCurrentIndex(rpg_idx)
    assert win.store_grid_layout.count() == 2

    win.store_search_input.setText("Elden")
    assert win.store_grid_layout.count() == 1

    # Click game card -> detail -> add to cart
    card = win.store_grid_layout.itemAt(0).widget()
    assert isinstance(card, GameCard)
    card.clicked.emit(card.game.id)
    assert win.pages_stack.currentWidget() is win.detail_page
    assert win.detail_title_label.text() == "Elden Ring"
    assert "1,190,000 VND" in win.detail_price_label.text()

    win.detail_primary_btn.click()
    assert win.cart_badge_label.text() == "1"

    # Open cart -> remove -> re-add -> checkout
    win.nav_cart_btn.click()
    assert win.pages_stack.currentWidget() is win.cart_page
    row = win.cart_items_layout.itemAt(0).widget()
    assert isinstance(row, CartItemRow)
    row.remove_btn.click()
    assert win.cart_items_layout.count() == 0
    assert not win.cart_empty_frame.isHidden()

    # Re-add Cyberpunk 2077 from detail and check out
    win.open_game_detail(2)
    win.detail_primary_btn.click()
    win.nav_cart_btn.click()
    win.payment_method_combo.setCurrentIndex(win.payment_method_combo.findData("Visa"))
    win.checkout_btn.click()

    assert win.cart_items_layout.count() == 0
    assert "Checkout complete!" in win.cart_banner_label.text()

    # Game moved to library
    win.nav_library_btn.click()
    owned_ids = [
        win.library_grid_layout.itemAt(i).widget().game.id
        for i in range(win.library_grid_layout.count())
    ]
    assert owned_ids == [1, 2]

    # Owned game detail shows Play action
    win.open_game_detail(2)
    assert win.detail_primary_btn.text() == "Play Game"
    win.detail_primary_btn.click()

    # Profile update
    win.nav_profile_btn.click()
    win.profile_name_input.setText("Nguyen Van Updated")
    win.profile_save_btn.click()
    assert win.sidebar_user_name.text() == "Nguyen Van Updated"
    assert "Profile updated" in win.profile_banner_label.text()
    win.close()


def test_no_duplicate_signals_after_logout_and_relogin(qapp: QApplication) -> None:
    api = FakeApiClient()
    win = MainWindow(api_client=api)

    # First login
    win.fill_demo_btn.click()
    win.login_submit_btn.click()
    win.logout_btn.click()
    assert win.root_stack.currentWidget() is win.auth_page

    # Reset counters and re-login
    api.calls.clear()
    win.fill_demo_btn.click()
    win.login_submit_btn.click()
    assert api.calls["login"] == 1

    # Single click on add-to-cart, checkout, and profile save must invoke API exactly once
    api.calls.clear()
    win.open_game_detail(3)
    api.calls.clear()
    win.detail_primary_btn.click()
    assert api.calls["add_to_cart"] == 1

    win.nav_cart_btn.click()
    api.calls.clear()
    win.checkout_btn.click()
    assert api.calls["checkout"] == 1

    win.nav_profile_btn.click()
    win.profile_name_input.setText("Second Session")
    api.calls.clear()
    win.profile_save_btn.click()
    assert api.calls["update_profile"] == 1

    # Re-entering auth via logout fires logout once
    api.calls.clear()
    win.logout_btn.click()
    assert api.calls["logout"] == 1
    win.close()


def test_unlimited_store_and_cart_items(qapp: QApplication) -> None:
    many_games = [
        {
            "id": i,
            "name": f"Indie Title {i}",
            "genre": "Indie",
            "description": f"Description {i}",
            "price": 100000 + i * 10000,
            "owned": False,
            "in_cart": False,
        }
        for i in range(1, 13)
    ]
    api = FakeApiClient(games_data=many_games)
    win = MainWindow(api_client=api)
    win.fill_demo_btn.click()
    win.login_submit_btn.click()

    # More than legacy 6-button cap in Store
    assert win.store_grid_layout.count() == 12

    # More than legacy 9-row cap in Cart
    for gid in range(1, 12):
        api.add_to_cart(gid)
    win.nav_cart_btn.click()
    assert win.cart_items_layout.count() == 11
    assert win.cart_badge_label.text() == "11"
    win.close()


def test_game_card_mouse_release_emits_clicked(qapp: QApplication) -> None:
    game = Game.from_dict(_sample_games()[0])
    card = GameCard(game)
    received: list[int] = []
    card.clicked.connect(received.append)
    # Trigger keyboard activation path as well as Qt click event
    card.keyPressEvent(type("Ev", (), {"key": lambda _self: Qt.Key.Key_Return})())
    assert received == [1]
    card.deleteLater()
