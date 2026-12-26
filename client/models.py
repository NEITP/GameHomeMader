"""Typed data models for the Games Traders REST API."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def format_vnd(amount: int) -> str:
    """Format an integer VND amount with thousands separators."""
    return f"{int(amount):,} VND"


@dataclass(slots=True)
class User:
    """Authenticated user account."""

    id: int
    name: str
    email: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> User:
        return cls(
            id=int(data["id"]),
            name=str(data.get("name", "")),
            email=str(data.get("email", "")),
        )


@dataclass(slots=True)
class Game:
    """Game catalog entry returned by the backend API."""

    id: int
    name: str
    genre: str
    description: str
    price: int
    demo_file: str = ""
    images: str = ""
    videos: str = ""
    owned: bool = False
    in_cart: bool = False
    wishlisted: bool = False
    average_rating: float | None = None
    review_count: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Game:
        raw_avg = data.get("average_rating")
        avg_rating = float(raw_avg) if isinstance(raw_avg, (int, float)) else None
        return cls(
            id=int(data["id"]),
            name=str(data.get("name", "")),
            genre=str(data.get("genre", "")),
            description=str(data.get("description", "")),
            price=int(data.get("price", 0)),
            demo_file=str(data.get("demo_file") or ""),
            images=str(data.get("images") or ""),
            videos=str(data.get("videos") or ""),
            owned=bool(data.get("owned", False)),
            in_cart=bool(data.get("in_cart", False)),
            wishlisted=bool(data.get("wishlisted", False)),
            average_rating=avg_rating,
            review_count=int(data.get("review_count") or 0),
        )


@dataclass(slots=True)
class CartItem:
    """Pending transaction representing an item in the user's cart."""

    transaction_id: int
    game_id: int
    price: int
    created_at: str
    game: Game

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CartItem:
        game_data = data.get("game") or {
            "id": data["game_id"],
            "name": data.get("game_name", f"Game #{data['game_id']}"),
            "genre": data.get("genre", ""),
            "description": data.get("description", ""),
            "price": data.get("price", 0),
        }
        return cls(
            transaction_id=int(data["transaction_id"]),
            game_id=int(data["game_id"]),
            price=int(data.get("price", game_data.get("price", 0))),
            created_at=str(data.get("created_at") or ""),
            game=Game.from_dict(game_data),
        )


@dataclass(slots=True)
class WishlistItem:
    """Saved game inside the user's wishlist."""

    game_id: int
    created_at: str
    game: Game

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WishlistItem:
        game_data = data.get("game") or {
            "id": data["game_id"],
            "name": f"Game #{data['game_id']}",
            "genre": "",
            "description": "",
            "price": 0,
        }
        return cls(
            game_id=int(data["game_id"]),
            created_at=str(data.get("created_at") or ""),
            game=Game.from_dict(game_data),
        )


@dataclass(slots=True)
class Review:
    """Community rating and comment submitted by a verified game owner."""

    id: int
    user_id: int
    game_id: int
    user_name: str
    rating: int
    comment: str
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Review:
        return cls(
            id=int(data.get("id", 0)),
            user_id=int(data.get("user_id", 0)),
            game_id=int(data.get("game_id", 0)),
            user_name=str(data.get("user_name") or "Player"),
            rating=int(data.get("rating", 5)),
            comment=str(data.get("comment") or ""),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
        )


@dataclass(slots=True)
class CouponValidation:
    """Server-validated promo code discount quote against the active cart."""

    code: str
    discount_type: str
    discount_value: int
    subtotal: int
    discount_amount: int
    final_total: int

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CouponValidation:
        return cls(
            code=str(data.get("code", "")),
            discount_type=str(data.get("discount_type", "")),
            discount_value=int(data.get("discount_value", 0)),
            subtotal=int(data.get("subtotal", 0)),
            discount_amount=int(data.get("discount_amount", 0)),
            final_total=int(data.get("final_total", 0)),
        )


@dataclass(slots=True)
class UserStats:
    """Aggregated account spending and engagement metrics."""

    total_spent: int = 0
    total_discount_saved: int = 0
    owned_count: int = 0
    cart_count: int = 0
    wishlist_count: int = 0
    review_count: int = 0
    favorite_genre: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UserStats:
        fav = data.get("favorite_genre")
        return cls(
            total_spent=int(data.get("total_spent", 0)),
            total_discount_saved=int(data.get("total_discount_saved", 0)),
            owned_count=int(data.get("owned_count", 0)),
            cart_count=int(data.get("cart_count", 0)),
            wishlist_count=int(data.get("wishlist_count", 0)),
            review_count=int(data.get("review_count", 0)),
            favorite_genre=str(fav) if fav else None,
        )


@dataclass(slots=True)
class PaymentRecord:
    """Completed payment record returned by checkout."""

    id: int
    transaction_id: int
    payment_method: str
    amount: int
    transaction_id_number: str
    discount_amount: int = 0
    coupon_code: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PaymentRecord:
        return cls(
            id=int(data.get("id", 0)),
            transaction_id=int(data.get("transaction_id", 0)),
            payment_method=str(data.get("payment_method", "")),
            amount=int(data.get("amount", 0)),
            transaction_id_number=str(data.get("transaction_id_number", "")),
            discount_amount=int(data.get("discount_amount") or 0),
            coupon_code=str(data.get("coupon_code") or ""),
        )


@dataclass(slots=True)
class CheckoutResult:
    """Summary returned after checking out pending cart items."""

    payments: list[PaymentRecord] = field(default_factory=list)
    total_paid: int = 0
    completed_game_ids: list[int] = field(default_factory=list)
    subtotal: int = 0
    discount_amount: int = 0
    coupon_code: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CheckoutResult:
        payments = [PaymentRecord.from_dict(p) for p in data.get("payments", [])]
        completed = [int(gid) for gid in data.get("completed_game_ids", [])]
        total_paid = int(data.get("total_paid", 0))
        return cls(
            payments=payments,
            total_paid=total_paid,
            completed_game_ids=completed,
            subtotal=int(data.get("subtotal", total_paid)),
            discount_amount=int(data.get("discount_amount") or 0),
            coupon_code=str(data.get("coupon_code") or ""),
        )


@dataclass(slots=True)
class Transaction:
    """Transaction history entry for the current user."""

    id: int
    user_id: int
    game_id: int
    price: int
    status: str
    created_at: str = ""
    updated_at: str = ""
    game_name: str = ""
    payment_method: str = ""
    transaction_id_number: str = ""
    discount_amount: int = 0
    coupon_code: str = ""
    game: Game | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transaction:
        raw_game = data.get("game")
        game = Game.from_dict(raw_game) if isinstance(raw_game, dict) else None
        game_name = str(data.get("game_name") or (game.name if game else ""))
        return cls(
            id=int(data.get("id", 0)),
            user_id=int(data.get("user_id", 0)),
            game_id=int(data.get("game_id", 0)),
            price=int(data.get("price", 0)),
            status=str(data.get("status", "")),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            game_name=game_name,
            payment_method=str(data.get("payment_method") or ""),
            transaction_id_number=str(data.get("transaction_id_number") or ""),
            discount_amount=int(data.get("discount_amount") or 0),
            coupon_code=str(data.get("coupon_code") or ""),
            game=game,
        )
