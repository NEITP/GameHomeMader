"""Reusable PySide6 widgets and image helpers for Games Traders."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from client.models import CartItem, Game, Review, Transaction, WishlistItem, format_vnd
from client.ui.theme import ACCENT, ASSETS_DIR, BG_CARD, BG_SIDEBAR, TEXT_PRIMARY, TEXT_SECONDARY


def icon_path(name: str) -> Path:
    """Return the absolute path to a bundled UI icon."""
    return ASSETS_DIR / "icons" / name


def load_icon(name: str) -> QIcon:
    """Load an icon safely from client/assets/icons."""
    path = icon_path(name)
    if path.is_file():
        return QIcon(str(path))
    return QIcon()


def resolve_game_cover(game: Game) -> Path | None:
    """Resolve a local cover image path safely with no path traversal."""
    games_dir = (ASSETS_DIR / "images" / "games").resolve()
    candidate = (games_dir / f"game{game.id}.png").resolve()
    if candidate.is_file() and candidate.parent == games_dir:
        return candidate

    if game.images and "/" not in game.images and "\\" not in game.images:
        named = (games_dir / game.images).resolve()
        if named.is_file() and named.parent == games_dir:
            return named
    return None


def _rounded_rect_path(width: int, height: int, radius: int, top_only: bool) -> QPainterPath:
    path = QPainterPath()
    rect = QRectF(0, 0, float(width), float(height))
    if not top_only:
        path.addRoundedRect(rect, radius, radius)
        return path

    r = float(radius)
    path.moveTo(0, r)
    path.quadTo(0, 0, r, 0)
    path.lineTo(width - r, 0)
    path.quadTo(width, 0, width, r)
    path.lineTo(width, height)
    path.lineTo(0, height)
    path.closeSubpath()
    return path


def rounded_cover_pixmap(
    pixmap: QPixmap,
    width: int,
    height: int,
    radius: int = 10,
    top_only: bool = False,
) -> QPixmap:
    """Center-crop and round a pixmap cleanly using antialiased clipping."""
    scaled = pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    offset_x = max(0, (scaled.width() - width) // 2)
    offset_y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(offset_x, offset_y, width, height)

    result = QPixmap(width, height)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.setClipPath(_rounded_rect_path(width, height, radius, top_only=top_only))
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


def _placeholder_pixmap(title: str, genre: str, width: int, height: int) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(0, 0, width, height)
    grad.setColorAt(0.0, QColor("#2a2f3d"))
    grad.setColorAt(1.0, QColor("#181c23"))
    painter.fillRect(0, 0, width, height, grad)

    painter.fillRect(0, height - 4, width, 4, QColor(ACCENT))

    initial = (title.strip()[:2] or "GT").upper()
    title_font = QFont("Segoe UI", max(14, height // 5), QFont.Weight.Bold)
    painter.setFont(title_font)
    painter.setPen(QColor(ACCENT))
    painter.drawText(
        QRectF(16, 0, width - 32, height * 0.72),
        Qt.AlignmentFlag.AlignCenter,
        initial,
    )

    if genre:
        sub_font = QFont("Segoe UI", max(9, height // 14), QFont.Weight.DemiBold)
        painter.setFont(sub_font)
        painter.setPen(QColor(TEXT_SECONDARY))
        painter.drawText(
            QRectF(16, height * 0.56, width - 32, height * 0.30),
            Qt.AlignmentFlag.AlignCenter,
            genre,
        )
    painter.end()
    return pixmap


def load_game_pixmap(
    game: Game,
    width: int,
    height: int,
    radius: int = 10,
    top_only: bool = False,
) -> QPixmap:
    """Load and round a game's cover artwork, falling back to a styled placeholder."""
    cover_path = resolve_game_cover(game)
    source = QPixmap(str(cover_path)) if cover_path is not None else QPixmap()
    if source.isNull():
        source = _placeholder_pixmap(game.name, game.genre, width, height)
    return rounded_cover_pixmap(source, width, height, radius=radius, top_only=top_only)


def circular_avatar_pixmap(image_path: Path, size: int, border_color: str = ACCENT) -> QPixmap:
    """Render a circular avatar image with a subtle accent border ring."""
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    source = QPixmap(str(image_path)) if image_path.is_file() else QPixmap()

    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    inset = 2
    circle = QRectF(inset, inset, size - inset * 2, size - inset * 2)
    clip = QPainterPath()
    clip.addEllipse(circle)

    painter.save()
    painter.setClipPath(clip)
    if source.isNull():
        painter.fillRect(circle, QColor(BG_CARD))
        painter.setPen(QColor(TEXT_PRIMARY))
        painter.setFont(QFont("Segoe UI", max(10, size // 3), QFont.Weight.Bold))
        painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, "GT")
    else:
        scaled = source.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        ox = max(0, (scaled.width() - size) // 2)
        oy = max(0, (scaled.height() - size) // 2)
        painter.drawPixmap(0, 0, scaled.copy(ox, oy, size, size))
    painter.restore()

    pen = painter.pen()
    pen.setColor(QColor(border_color))
    pen.setWidth(2)
    painter.setPen(pen)
    painter.drawEllipse(circle)
    painter.end()
    return result


class BrandMark(QWidget):
    """Compact coral-pink rounded monogram badge used in sidebar and auth hero."""

    def __init__(self, size: int = 38, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, float(self.width()), float(self.height()))
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0.0, QColor("#f29b99"))
        grad.setColorAt(1.0, QColor("#dc6b69"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 10, 10)

        painter.setPen(QColor(BG_SIDEBAR))
        font_size = max(10, int(self.width() * 0.36))
        painter.setFont(QFont("Segoe UI", font_size, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "GT")
        painter.end()


def build_status_badge(game: Game, show_available: bool = False) -> QLabel | None:
    """Create a status badge label reflecting ownership/cart state."""
    if game.owned:
        badge = QLabel("OWNED")
        badge.setObjectName("StatusOwned")
        return badge
    if game.in_cart:
        badge = QLabel("IN CART")
        badge.setObjectName("StatusInCart")
        return badge
    if show_available:
        badge = QLabel("AVAILABLE")
        badge.setObjectName("StatusAvailable")
        return badge
    return None


class GameCard(QFrame):
    """Clickable game tile displaying artwork, title, genre pill, price, and status."""

    clicked = Signal(int)
    COVER_WIDTH = 280
    COVER_HEIGHT = 158

    def __init__(self, game: Game, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.game = game
        self.setObjectName("GameCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedWidth(self.COVER_WIDTH + 2)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 12)
        root.setSpacing(10)

        cover_container = QWidget(self)
        cover_container.setFixedSize(self.COVER_WIDTH, self.COVER_HEIGHT)
        cover_container.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.cover_label = QLabel(cover_container)
        self.cover_label.setGeometry(0, 0, self.COVER_WIDTH, self.COVER_HEIGHT)
        self.cover_label.setPixmap(
            load_game_pixmap(
                game,
                self.COVER_WIDTH,
                self.COVER_HEIGHT,
                radius=11,
                top_only=True,
            )
        )

        badge = build_status_badge(game)
        if badge is not None or game.wishlisted:
            overlay = QVBoxLayout(cover_container)
            overlay.setContentsMargins(10, 10, 10, 10)
            overlay.setSpacing(0)
            top_row = QHBoxLayout()
            top_row.setContentsMargins(0, 0, 0, 0)
            if game.wishlisted:
                heart = QLabel("♥ SAVED")
                heart.setObjectName("StatusInCart")
                top_row.addWidget(heart, 0, Qt.AlignmentFlag.AlignLeft)
            top_row.addStretch(1)
            if badge is not None:
                badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                top_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignRight)
            overlay.addLayout(top_row)
            overlay.addStretch(1)

        root.addWidget(cover_container)

        body = QVBoxLayout()
        body.setContentsMargins(12, 0, 12, 0)
        body.setSpacing(8)

        self.title_label = QLabel(game.name)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(False)
        self.title_label.setToolTip(game.name)
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        body.addWidget(self.title_label)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(8)

        self.genre_label = QLabel(game.genre)
        self.genre_label.setObjectName("GenrePill")
        self.genre_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        meta_row.addWidget(self.genre_label, 0, Qt.AlignmentFlag.AlignLeft)

        if game.review_count > 0 and game.average_rating is not None:
            rating_lbl = QLabel(f"★ {game.average_rating:.1f} ({game.review_count})")
            rating_lbl.setObjectName("Caption")
            rating_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            meta_row.addWidget(rating_lbl, 0, Qt.AlignmentFlag.AlignLeft)

        meta_row.addStretch(1)

        self.price_label = QLabel("Owned" if game.owned else format_vnd(game.price))
        self.price_label.setObjectName("CardPrice")
        if game.owned:
            self.price_label.setStyleSheet("color: #34D399;")
        self.price_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        meta_row.addWidget(self.price_label, 0, Qt.AlignmentFlag.AlignRight)

        body.addLayout(meta_row)
        root.addLayout(body)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit(self.game.id)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.game.id)
            return
        super().keyPressEvent(event)


class CartItemRow(QFrame):
    """Cart line item displaying thumbnail, metadata, formatted price, and Remove button."""

    remove_clicked = Signal(int)
    open_clicked = Signal(int)

    def __init__(self, item: CartItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.item = item
        self.setObjectName("CartItemRow")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 16, 12)
        layout.setSpacing(14)

        self.thumb_label = QLabel()
        self.thumb_label.setFixedSize(160, 90)
        self.thumb_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.thumb_label.setPixmap(load_game_pixmap(item.game, 160, 90, radius=8))
        layout.addWidget(self.thumb_label)

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 2, 0, 2)
        info_col.setSpacing(6)

        self.title_label = QLabel(item.game.name)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setStyleSheet("font-size: 16px;")
        info_col.addWidget(self.title_label)

        tag_row = QHBoxLayout()
        tag_row.setContentsMargins(0, 0, 0, 0)
        tag_row.setSpacing(8)
        genre_pill = QLabel(item.game.genre)
        genre_pill.setObjectName("GenrePill")
        tag_row.addWidget(genre_pill)
        status_label = QLabel("PENDING")
        status_label.setObjectName("StatusInCart")
        tag_row.addWidget(status_label)
        tag_row.addStretch(1)
        info_col.addLayout(tag_row)

        desc = item.game.description.strip()
        if len(desc) > 105:
            desc = desc[:102].rstrip() + "..."
        desc_label = QLabel(desc)
        desc_label.setObjectName("Caption")
        desc_label.setWordWrap(True)
        info_col.addWidget(desc_label)
        info_col.addStretch(1)

        layout.addLayout(info_col, 1)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 2, 0, 2)
        right_col.setSpacing(10)
        right_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.price_label = QLabel(format_vnd(item.price))
        self.price_label.setObjectName("CardPrice")
        self.price_label.setStyleSheet("font-size: 16px;")
        self.price_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self.price_label)

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setObjectName("DangerGhostButton")
        self.remove_btn.setIcon(load_icon("trash-2.svg"))
        self.remove_btn.setIconSize(QSize(14, 14))
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(self._on_remove)
        right_col.addWidget(self.remove_btn, 0, Qt.AlignmentFlag.AlignRight)

        layout.addLayout(right_col)

    def _on_remove(self) -> None:
        self.remove_clicked.emit(self.item.game_id)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.thumb_label.geometry().contains(event.position().toPoint())
        ):
            self.open_clicked.emit(self.item.game_id)
        super().mouseReleaseEvent(event)


class WishlistItemRow(QFrame):
    """Saved wishlist row with Move to Cart and Remove actions."""

    move_to_cart_clicked = Signal(int)
    remove_clicked = Signal(int)
    open_clicked = Signal(int)

    def __init__(self, item: WishlistItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.item = item
        self.setObjectName("CartItemRow")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 16, 12)
        layout.setSpacing(14)

        self.thumb_label = QLabel()
        self.thumb_label.setFixedSize(160, 90)
        self.thumb_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.thumb_label.setPixmap(load_game_pixmap(item.game, 160, 90, radius=8))
        layout.addWidget(self.thumb_label)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)
        title = QLabel(item.game.name)
        title.setObjectName("CardTitle")
        title.setStyleSheet("font-size: 16px;")
        info_col.addWidget(title)

        genre = QLabel(item.game.genre)
        genre.setObjectName("GenrePill")
        genre.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        info_col.addWidget(genre)
        info_col.addStretch(1)
        layout.addLayout(info_col, 1)

        right_col = QVBoxLayout()
        right_col.setSpacing(8)
        right_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        price = QLabel(format_vnd(item.game.price))
        price.setObjectName("CardPrice")
        price.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(price)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.move_btn = QPushButton("Move to Cart")
        self.move_btn.setObjectName("PrimaryButton")
        self.move_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.move_btn.clicked.connect(lambda: self.move_to_cart_clicked.emit(self.item.game_id))

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setObjectName("DangerGhostButton")
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(lambda: self.remove_clicked.emit(self.item.game_id))
        btn_row.addWidget(self.move_btn)
        btn_row.addWidget(self.remove_btn)
        right_col.addLayout(btn_row)
        layout.addLayout(right_col)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.thumb_label.geometry().contains(event.position().toPoint())
        ):
            self.open_clicked.emit(self.item.game_id)
        super().mouseReleaseEvent(event)


class OrderHistoryRow(QFrame):
    """Order history row displaying payment method, discount, UUID receipt, and view action."""

    receipt_clicked = Signal(int)

    def __init__(self, tx: Transaction, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tx = tx
        self.setObjectName("CartItemRow")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(4)
        title = QLabel(tx.game_name or f"Game #{tx.game_id}")
        title.setObjectName("CardTitle")
        left.addWidget(title)

        meta_parts = [tx.created_at or "", tx.payment_method or "Pending"]
        if tx.coupon_code:
            meta_parts.append(f"Coupon: {tx.coupon_code} (-{format_vnd(tx.discount_amount)})")
        if tx.transaction_id_number:
            meta_parts.append(f"Receipt: {tx.transaction_id_number[:12]}...")
        meta = QLabel(" · ".join(part for part in meta_parts if part))
        meta.setObjectName("Caption")
        left.addWidget(meta)
        layout.addLayout(left, 1)

        status_lbl = QLabel(tx.status.upper())
        status_lbl.setObjectName("StatusOwned" if tx.status == "completed" else "StatusInCart")
        layout.addWidget(status_lbl)

        net_amount = max(0, tx.price - tx.discount_amount)
        amount_lbl = QLabel(format_vnd(net_amount))
        amount_lbl.setObjectName("CardPrice")
        amount_lbl.setMinimumWidth(115)
        amount_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(amount_lbl)

        self.receipt_btn = QPushButton("Receipt")
        self.receipt_btn.setObjectName("GhostButton")
        self.receipt_btn.setEnabled(tx.status == "completed")
        self.receipt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.receipt_btn.clicked.connect(lambda: self.receipt_clicked.emit(self.tx.id))
        layout.addWidget(self.receipt_btn)


class ReviewRow(QFrame):
    """Single community review card displaying author, star rating, and comment."""

    def __init__(self, review: Review, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatBox")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)

        top = QHBoxLayout()
        author = QLabel(review.user_name)
        author.setStyleSheet("font-weight: 700;")
        stars = "★" * review.rating + "☆" * (5 - review.rating)
        stars_lbl = QLabel(f"{stars} ({review.rating}/5)")
        stars_lbl.setObjectName("CardPrice")
        date_lbl = QLabel(review.updated_at or review.created_at)
        date_lbl.setObjectName("Caption")
        top.addWidget(author)
        top.addSpacing(8)
        top.addWidget(stars_lbl)
        top.addStretch(1)
        top.addWidget(date_lbl)
        lay.addLayout(top)

        if review.comment:
            body = QLabel(review.comment)
            body.setObjectName("Subtitle")
            body.setWordWrap(True)
            lay.addWidget(body)
