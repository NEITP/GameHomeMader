"""Main application window for the Games Traders PySide6 desktop client."""

from __future__ import annotations

from urllib.parse import urlparse

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from client.api_client import PAYMENT_METHODS, ApiClient, ApiError
from client.models import CartItem, Game, Transaction, User, WishlistItem, format_vnd
from client.ui.theme import ASSETS_DIR, DARK_THEME_QSS, LIGHT_THEME_QSS
from client.ui.widgets import (
    BrandMark,
    CartItemRow,
    GameCard,
    OrderHistoryRow,
    ReviewRow,
    WishlistItemRow,
    build_status_badge,
    circular_avatar_pixmap,
    load_game_pixmap,
    load_icon,
)

DEMO_EMAIL = "nguyenvanan@example.com"
DEMO_PASSWORD = "123456"


def _clear_layout(layout: QLayout) -> None:
    """Remove and schedule deletion for every widget inside a layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        else:
            child_layout = item.layout()
            if child_layout is not None:
                _clear_layout(child_layout)


def _is_safe_http_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


class MainWindow(QMainWindow):
    """Games Traders desktop window with Auth, Store, Library, Detail, Cart, and Profile."""

    def __init__(
        self,
        api_client: ApiClient | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.api = api_client or ApiClient()

        self._current_user: User | None = None
        self._store_games: list[Game] = []
        self._library_games: list[Game] = []
        self._wishlist_items: list[WishlistItem] = []
        self._orders: list[Transaction] = []
        self._cart_items: list[CartItem] = []
        self._cart_total: int = 0
        self._applied_coupon_code: str = ""
        self._applied_discount: int = 0
        self._completed_orders_count: int = 0
        self._selected_game: Game | None = None
        self._active_section: str = "store"
        self._last_list_section: str = "store"
        self._known_genres: set[str] = set()
        self._store_columns: int = 3
        self._library_columns: int = 3
        self._theme_mode: str = "dark"

        self.setWindowTitle("Games Traders")
        self.resize(1200, 760)
        self.setMinimumSize(960, 640)
        app_icon_path = ASSETS_DIR / "icons" / "icon-app-user.png"
        if app_icon_path.is_file():
            self.setWindowIcon(QIcon(str(app_icon_path)))
        self.setStyleSheet(DARK_THEME_QSS)

        self._root_widget = QWidget(self)
        self._root_widget.setObjectName("CentralRoot")
        self.setCentralWidget(self._root_widget)

        root_layout = QVBoxLayout(self._root_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.root_stack = QStackedWidget()
        root_layout.addWidget(self.root_stack)

        self.auth_page = self._build_auth_page()
        self.shell_page = self._build_shell_page()
        self.root_stack.addWidget(self.auth_page)
        self.root_stack.addWidget(self.shell_page)

        self._connect_signals()
        self._switch_auth_tab("login")
        self._set_active_nav("store")
        self.root_stack.setCurrentWidget(self.auth_page)

    # ------------------------------------------------------------------
    # UI Builders
    # ------------------------------------------------------------------

    def _build_auth_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("AuthPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)

        card = QFrame()
        card.setObjectName("AuthCard")
        card.setFixedSize(880, 540)
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # Left visual hero column
        hero = QFrame()
        hero.setObjectName("AuthHero")
        hero.setFixedWidth(400)
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(36, 36, 36, 32)
        hero_layout.setSpacing(18)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        brand_row.addWidget(BrandMark(42))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        b_title = QLabel("Games Traders")
        b_title.setObjectName("BrandTitle")
        b_sub = QLabel("DESKTOP STORE")
        b_sub.setObjectName("BrandSubtitle")
        brand_text.addWidget(b_title)
        brand_text.addWidget(b_sub)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        hero_layout.addLayout(brand_row)

        hero_layout.addSpacing(8)
        heading = QLabel("Your games.\nOne clean library.")
        heading.setObjectName("HeroHeading")
        hero_layout.addWidget(heading)

        desc = QLabel(
            "Browse curated PC titles, manage your cart, and check out securely "
            "through the Games Traders API."
        )
        desc.setObjectName("Subtitle")
        desc.setWordWrap(True)
        hero_layout.addWidget(desc)

        hero_layout.addSpacing(6)
        highlights = [
            ("check-circle.svg", "Instant library access after atomic checkout"),
            ("shopping-cart.svg", "Live shopping cart with VND pricing"),
            ("lock.svg", "Token-authenticated sessions & hashed passwords"),
        ]
        for icon_file, text in highlights:
            h_row = QHBoxLayout()
            h_row.setSpacing(10)
            ic = QLabel()
            ic.setFixedSize(18, 18)
            ic.setPixmap(load_icon(icon_file).pixmap(16, 16))
            lbl = QLabel(text)
            lbl.setObjectName("Caption")
            lbl.setStyleSheet("color: #C7CCD6; font-size: 12px;")
            h_row.addWidget(ic)
            h_row.addWidget(lbl, 1)
            hero_layout.addLayout(h_row)

        hero_layout.addStretch(1)

        # Mini artwork strip using bundled cover art
        strip_label = QLabel("FEATURED IN CATALOG")
        strip_label.setObjectName("BrandSubtitle")
        strip_label.setStyleSheet("color: #737B8C; font-size: 10px; letter-spacing: 1.2px;")
        hero_layout.addWidget(strip_label)

        strip = QHBoxLayout()
        strip.setSpacing(8)
        for gid, name in ((1, "GTA 5"), (2, "Cyberpunk 2077"), (3, "God of War Ragnarok")):
            thumb = QLabel()
            thumb.setFixedSize(102, 58)
            preview = Game(id=gid, name=name, genre="", description="", price=0)
            thumb.setPixmap(load_game_pixmap(preview, 102, 58, radius=6))
            strip.addWidget(thumb)
        hero_layout.addLayout(strip)

        card_layout.addWidget(hero)

        # Right form column
        form_wrap = QWidget()
        form_layout = QVBoxLayout(form_wrap)
        form_layout.setContentsMargins(42, 36, 42, 32)
        form_layout.setSpacing(16)

        tab_row = QHBoxLayout()
        tab_row.setSpacing(0)
        self.login_tab_btn = QPushButton("Sign In")
        self.login_tab_btn.setObjectName("TabButton")
        self.login_tab_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.register_tab_btn = QPushButton("Create Account")
        self.register_tab_btn.setObjectName("TabButton")
        self.register_tab_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        tab_row.addWidget(self.login_tab_btn, 1)
        tab_row.addWidget(self.register_tab_btn, 1)
        form_layout.addLayout(tab_row)

        self.auth_error_label = QLabel()
        self.auth_error_label.setObjectName("BannerError")
        self.auth_error_label.setWordWrap(True)
        self.auth_error_label.hide()
        form_layout.addWidget(self.auth_error_label)

        self.auth_stack = QStackedWidget()

        # Login form
        login_widget = QWidget()
        l_lay = QVBoxLayout(login_widget)
        l_lay.setContentsMargins(0, 8, 0, 0)
        l_lay.setSpacing(12)

        lbl_le = QLabel("Email Address")
        lbl_le.setObjectName("FieldLabel")
        l_lay.addWidget(lbl_le)
        self.login_email_input = QLineEdit()
        self.login_email_input.setPlaceholderText("you@example.com")
        l_lay.addWidget(self.login_email_input)

        lbl_lp = QLabel("Password")
        lbl_lp.setObjectName("FieldLabel")
        l_lay.addWidget(lbl_lp)
        self.login_password_input = QLineEdit()
        self.login_password_input.setPlaceholderText("Enter your password")
        self.login_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        l_lay.addWidget(self.login_password_input)

        l_lay.addSpacing(6)
        self.login_submit_btn = QPushButton("Sign In")
        self.login_submit_btn.setObjectName("PrimaryButton")
        self.login_submit_btn.setMinimumHeight(40)
        self.login_submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        l_lay.addWidget(self.login_submit_btn)

        l_lay.addSpacing(8)
        hint_box = QFrame()
        hint_box.setObjectName("DemoHintBox")
        h_lay = QHBoxLayout(hint_box)
        h_lay.setContentsMargins(12, 10, 12, 10)
        h_lay.setSpacing(8)
        hint_text = QLabel(f"Demo account:\n{DEMO_EMAIL} / {DEMO_PASSWORD}")
        hint_text.setObjectName("Caption")
        hint_text.setStyleSheet("color: #A3AAB8; font-size: 12px;")
        h_lay.addWidget(hint_text, 1)
        self.fill_demo_btn = QPushButton("Use Demo")
        self.fill_demo_btn.setObjectName("GhostButton")
        self.fill_demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        h_lay.addWidget(self.fill_demo_btn)
        l_lay.addWidget(hint_box)
        l_lay.addStretch(1)

        # Register form
        reg_widget = QWidget()
        r_lay = QVBoxLayout(reg_widget)
        r_lay.setContentsMargins(0, 8, 0, 0)
        r_lay.setSpacing(10)

        lbl_rn = QLabel("Full Name")
        lbl_rn.setObjectName("FieldLabel")
        r_lay.addWidget(lbl_rn)
        self.register_name_input = QLineEdit()
        self.register_name_input.setPlaceholderText("e.g. Alex Nguyen")
        r_lay.addWidget(self.register_name_input)

        lbl_re = QLabel("Email Address")
        lbl_re.setObjectName("FieldLabel")
        r_lay.addWidget(lbl_re)
        self.register_email_input = QLineEdit()
        self.register_email_input.setPlaceholderText("you@example.com")
        r_lay.addWidget(self.register_email_input)

        lbl_rp = QLabel("Password")
        lbl_rp.setObjectName("FieldLabel")
        r_lay.addWidget(lbl_rp)
        self.register_password_input = QLineEdit()
        self.register_password_input.setPlaceholderText("At least 6 characters")
        self.register_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        r_lay.addWidget(self.register_password_input)

        r_lay.addSpacing(8)
        self.register_submit_btn = QPushButton("Create Account")
        self.register_submit_btn.setObjectName("PrimaryButton")
        self.register_submit_btn.setMinimumHeight(40)
        self.register_submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        r_lay.addWidget(self.register_submit_btn)

        reg_note = QLabel("New accounts are signed in automatically after registration.")
        reg_note.setObjectName("Caption")
        reg_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        r_lay.addWidget(reg_note)
        r_lay.addStretch(1)

        self.auth_stack.addWidget(login_widget)
        self.auth_stack.addWidget(reg_widget)
        form_layout.addWidget(self.auth_stack, 1)

        card_layout.addWidget(form_wrap, 1)
        row.addWidget(card)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        return page

    def _build_shell_page(self) -> QWidget:
        shell = QWidget()
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Left sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(244)
        s_lay = QVBoxLayout(sidebar)
        s_lay.setContentsMargins(16, 22, 16, 18)
        s_lay.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_row.addWidget(BrandMark(36))
        b_col = QVBoxLayout()
        b_col.setSpacing(0)
        b_title = QLabel("Games Traders")
        b_title.setObjectName("BrandTitle")
        b_title.setStyleSheet("font-size: 15px;")
        b_sub = QLabel("DESKTOP STORE")
        b_sub.setObjectName("BrandSubtitle")
        b_col.addWidget(b_title)
        b_col.addWidget(b_sub)
        brand_row.addLayout(b_col)
        brand_row.addStretch(1)
        s_lay.addLayout(brand_row)

        s_lay.addSpacing(22)
        nav_caption = QLabel("MENU")
        nav_caption.setObjectName("Caption")
        nav_caption.setStyleSheet(
            "font-size: 10px; font-weight: 700; letter-spacing: 1.3px; padding-left: 8px;"
        )
        s_lay.addWidget(nav_caption)

        self.nav_store_btn = self._make_nav_button("Store", "home.svg")
        self.nav_library_btn = self._make_nav_button("Library", "book-open.svg")
        self.nav_wishlist_btn = self._make_nav_button("Wishlist", "tag.svg")

        # Cart row overlays live count badge cleanly at right edge
        cart_wrap = QWidget()
        cart_row = QHBoxLayout(cart_wrap)
        cart_row.setContentsMargins(0, 0, 0, 0)
        cart_row.setSpacing(0)
        self.nav_cart_btn = self._make_nav_button("Cart", "shopping-cart.svg")
        cart_row.addWidget(self.nav_cart_btn, 1)
        self.cart_badge_label = QLabel("0", self.nav_cart_btn)
        self.cart_badge_label.setObjectName("NavBadge")
        self.cart_badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cart_badge_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.cart_badge_label.hide()

        self.nav_orders_btn = self._make_nav_button("Orders", "credit-card.svg")
        self.nav_profile_btn = self._make_nav_button("Profile", "user.svg")

        s_lay.addWidget(self.nav_store_btn)
        s_lay.addWidget(self.nav_library_btn)
        s_lay.addWidget(self.nav_wishlist_btn)
        s_lay.addWidget(cart_wrap)
        s_lay.addWidget(self.nav_orders_btn)
        s_lay.addWidget(self.nav_profile_btn)

        s_lay.addStretch(1)

        self.theme_toggle_btn = QPushButton("  Light Theme")
        self.theme_toggle_btn.setObjectName("GhostButton")
        self.theme_toggle_btn.setIcon(load_icon("settings.svg"))
        self.theme_toggle_btn.setIconSize(QSize(14, 14))
        self.theme_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        s_lay.addWidget(self.theme_toggle_btn)

        # User summary pill
        user_pill = QFrame()
        user_pill.setObjectName("UserPill")
        up_lay = QHBoxLayout(user_pill)
        up_lay.setContentsMargins(10, 10, 10, 10)
        up_lay.setSpacing(10)
        self.sidebar_avatar = QLabel()
        self.sidebar_avatar.setFixedSize(36, 36)
        self.sidebar_avatar.setPixmap(
            circular_avatar_pixmap(ASSETS_DIR / "images" / "users" / "avt-user.jpg", 36)
        )
        up_lay.addWidget(self.sidebar_avatar)

        up_text = QVBoxLayout()
        up_text.setSpacing(1)
        self.sidebar_user_name = QLabel("Guest")
        self.sidebar_user_name.setStyleSheet("font-weight: 700; font-size: 13px;")
        self.sidebar_user_email = QLabel("")
        self.sidebar_user_email.setObjectName("Caption")
        self.sidebar_user_email.setStyleSheet("font-size: 11px;")
        up_text.addWidget(self.sidebar_user_name)
        up_text.addWidget(self.sidebar_user_email)
        up_lay.addLayout(up_text, 1)
        s_lay.addWidget(user_pill)

        self.logout_btn = QPushButton("  Log Out")
        self.logout_btn.setObjectName("LogoutButton")
        self.logout_btn.setIcon(load_icon("log-out.svg"))
        self.logout_btn.setIconSize(QSize(16, 16))
        self.logout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        s_lay.addWidget(self.logout_btn)

        layout.addWidget(sidebar)

        # Right content area
        content = QWidget()
        content.setObjectName("ContentArea")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(0)

        self.pages_stack = QStackedWidget()
        self.store_page = self._build_store_page()
        self.library_page = self._build_library_page()
        self.wishlist_page = self._build_wishlist_page()
        self.detail_page = self._build_detail_page()
        self.cart_page = self._build_cart_page()
        self.orders_page = self._build_orders_page()
        self.profile_page = self._build_profile_page()

        self.pages_stack.addWidget(self.store_page)
        self.pages_stack.addWidget(self.library_page)
        self.pages_stack.addWidget(self.wishlist_page)
        self.pages_stack.addWidget(self.detail_page)
        self.pages_stack.addWidget(self.cart_page)
        self.pages_stack.addWidget(self.orders_page)
        self.pages_stack.addWidget(self.profile_page)

        c_lay.addWidget(self.pages_stack)
        layout.addWidget(content, 1)
        return shell

    def _make_nav_button(self, label: str, icon_name: str) -> QPushButton:
        btn = QPushButton(f"  {label}")
        btn.setObjectName("NavButton")
        btn.setIcon(load_icon(icon_name))
        btn.setIconSize(QSize(18, 18))
        btn.setMinimumHeight(40)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _build_store_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel("Game Store")
        title.setObjectName("PageTitle")
        self.store_subtitle_label = QLabel("Explore the catalog and add titles to your cart")
        self.store_subtitle_label.setObjectName("Subtitle")
        h_text.addWidget(title)
        h_text.addWidget(self.store_subtitle_label)
        header.addLayout(h_text, 1)

        self.store_refresh_btn = QPushButton("Refresh")
        self.store_refresh_btn.setObjectName("GhostButton")
        self.store_refresh_btn.setIcon(load_icon("refresh-cw.svg"))
        self.store_refresh_btn.setIconSize(QSize(14, 14))
        self.store_refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.store_refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        # Filter bar
        filters = QHBoxLayout()
        filters.setSpacing(12)

        self.store_search_input = QLineEdit()
        self.store_search_input.setPlaceholderText("Search by title, genre, or description...")
        self.store_search_input.addAction(
            load_icon("search.svg"),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.store_search_input.setClearButtonEnabled(True)
        filters.addWidget(self.store_search_input, 1)

        self.store_genre_combo = QComboBox()
        self.store_genre_combo.setMinimumWidth(160)
        self.store_genre_combo.addItem("All Genres", "")
        filters.addWidget(self.store_genre_combo)

        self.store_sort_combo = QComboBox()
        self.store_sort_combo.setMinimumWidth(155)
        for label, value in (
            ("Featured", ""),
            ("Price: Low to High", "price_asc"),
            ("Price: High to Low", "price_desc"),
            ("Name A–Z", "name_asc"),
            ("Top Rated", "rating_desc"),
        ):
            self.store_sort_combo.addItem(label, value)
        filters.addWidget(self.store_sort_combo)

        self.store_exclude_owned_cb = QCheckBox("Hide owned")
        self.store_exclude_owned_cb.setCursor(Qt.CursorShape.PointingHandCursor)
        filters.addWidget(self.store_exclude_owned_cb)
        layout.addLayout(filters)

        self.store_banner_label = QLabel()
        self.store_banner_label.setObjectName("BannerError")
        self.store_banner_label.setWordWrap(True)
        self.store_banner_label.hide()
        layout.addWidget(self.store_banner_label)

        # Scrollable grid area
        self.store_scroll = QScrollArea()
        self.store_scroll.setWidgetResizable(True)
        self.store_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_inner = QWidget()
        scroll_inner.setObjectName("ScrollContent")
        scroll_v = QVBoxLayout(scroll_inner)
        scroll_v.setContentsMargins(0, 4, 4, 16)
        scroll_v.setSpacing(16)

        self.store_grid_container = QWidget()
        self.store_grid_layout = QGridLayout(self.store_grid_container)
        self.store_grid_layout.setContentsMargins(0, 0, 0, 0)
        self.store_grid_layout.setHorizontalSpacing(18)
        self.store_grid_layout.setVerticalSpacing(18)
        self.store_grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll_v.addWidget(self.store_grid_container)

        self.store_empty_frame = self._make_empty_state(
            "No matching games found",
            "Try clearing your search term or selecting a different genre.",
        )
        self.store_empty_frame.hide()
        scroll_v.addWidget(self.store_empty_frame)
        scroll_v.addStretch(1)

        self.store_scroll.setWidget(scroll_inner)
        layout.addWidget(self.store_scroll, 1)
        return page

    def _build_library_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel("My Library")
        title.setObjectName("PageTitle")
        self.library_subtitle_label = QLabel("Games you own and can launch anytime")
        self.library_subtitle_label.setObjectName("Subtitle")
        h_text.addWidget(title)
        h_text.addWidget(self.library_subtitle_label)
        header.addLayout(h_text, 1)

        self.library_refresh_btn = QPushButton("Refresh")
        self.library_refresh_btn.setObjectName("GhostButton")
        self.library_refresh_btn.setIcon(load_icon("refresh-cw.svg"))
        self.library_refresh_btn.setIconSize(QSize(14, 14))
        self.library_refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.library_refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self.library_search_input = QLineEdit()
        self.library_search_input.setPlaceholderText("Search your owned games...")
        self.library_search_input.addAction(
            load_icon("search.svg"),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.library_search_input.setClearButtonEnabled(True)
        layout.addWidget(self.library_search_input)

        self.library_banner_label = QLabel()
        self.library_banner_label.setObjectName("BannerError")
        self.library_banner_label.setWordWrap(True)
        self.library_banner_label.hide()
        layout.addWidget(self.library_banner_label)

        self.library_scroll = QScrollArea()
        self.library_scroll.setWidgetResizable(True)
        self.library_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_inner = QWidget()
        scroll_inner.setObjectName("ScrollContent")
        scroll_v = QVBoxLayout(scroll_inner)
        scroll_v.setContentsMargins(0, 4, 4, 16)
        scroll_v.setSpacing(16)

        self.library_grid_container = QWidget()
        self.library_grid_layout = QGridLayout(self.library_grid_container)
        self.library_grid_layout.setContentsMargins(0, 0, 0, 0)
        self.library_grid_layout.setHorizontalSpacing(18)
        self.library_grid_layout.setVerticalSpacing(18)
        self.library_grid_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        scroll_v.addWidget(self.library_grid_container)

        self.library_empty_frame, self.library_empty_btn = self._make_empty_state_with_button(
            "Your library is empty",
            "Complete a purchase in the store to add games to your collection.",
            "Browse Store",
        )
        self.library_empty_frame.hide()
        scroll_v.addWidget(self.library_empty_frame)
        scroll_v.addStretch(1)

        self.library_scroll.setWidget(scroll_inner)
        layout.addWidget(self.library_scroll, 1)
        return page

    def _build_wishlist_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel("My Wishlist")
        title.setObjectName("PageTitle")
        self.wishlist_subtitle_label = QLabel("Save titles to buy later or move straight to cart")
        self.wishlist_subtitle_label.setObjectName("Subtitle")
        h_text.addWidget(title)
        h_text.addWidget(self.wishlist_subtitle_label)
        header.addLayout(h_text, 1)

        self.wishlist_refresh_btn = QPushButton("Refresh")
        self.wishlist_refresh_btn.setObjectName("GhostButton")
        self.wishlist_refresh_btn.setIcon(load_icon("refresh-cw.svg"))
        self.wishlist_refresh_btn.setIconSize(QSize(14, 14))
        self.wishlist_refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.wishlist_refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self.wishlist_banner_label = QLabel()
        self.wishlist_banner_label.setObjectName("BannerInfo")
        self.wishlist_banner_label.setWordWrap(True)
        self.wishlist_banner_label.hide()
        layout.addWidget(self.wishlist_banner_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("ScrollContent")
        inner_v = QVBoxLayout(inner)
        inner_v.setContentsMargins(0, 0, 6, 12)
        inner_v.setSpacing(12)

        self.wishlist_items_layout = QVBoxLayout()
        self.wishlist_items_layout.setSpacing(12)
        inner_v.addLayout(self.wishlist_items_layout)

        self.wishlist_empty_frame, self.wishlist_empty_btn = self._make_empty_state_with_button(
            "Your wishlist is empty",
            "Open any unowned game in the store and click Save to Wishlist.",
            "Browse Store",
        )
        self.wishlist_empty_frame.hide()
        inner_v.addWidget(self.wishlist_empty_frame)
        inner_v.addStretch(1)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)
        return page

    def _build_orders_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel("Order History")
        title.setObjectName("PageTitle")
        self.orders_subtitle_label = QLabel("Receipts, payment methods, and applied promo codes")
        self.orders_subtitle_label.setObjectName("Subtitle")
        h_text.addWidget(title)
        h_text.addWidget(self.orders_subtitle_label)
        header.addLayout(h_text, 1)

        self.orders_refresh_btn = QPushButton("Refresh")
        self.orders_refresh_btn.setObjectName("GhostButton")
        self.orders_refresh_btn.setIcon(load_icon("refresh-cw.svg"))
        self.orders_refresh_btn.setIconSize(QSize(14, 14))
        self.orders_refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.orders_refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self.orders_banner_label = QLabel()
        self.orders_banner_label.setObjectName("BannerInfo")
        self.orders_banner_label.setWordWrap(True)
        self.orders_banner_label.hide()
        layout.addWidget(self.orders_banner_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("ScrollContent")
        inner_v = QVBoxLayout(inner)
        inner_v.setContentsMargins(0, 0, 6, 12)
        inner_v.setSpacing(10)

        self.orders_items_layout = QVBoxLayout()
        self.orders_items_layout.setSpacing(10)
        inner_v.addLayout(self.orders_items_layout)

        self.orders_empty_frame, self.orders_empty_btn = self._make_empty_state_with_button(
            "No orders yet",
            "Completed purchases will appear here with downloadable Markdown receipts.",
            "Browse Store",
        )
        self.orders_empty_frame.hide()
        inner_v.addWidget(self.orders_empty_frame)
        inner_v.addStretch(1)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)
        return page

    def _build_detail_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(28, 20, 28, 16)
        outer.setSpacing(12)

        top_row = QHBoxLayout()
        self.detail_back_btn = QPushButton("Back")
        self.detail_back_btn.setObjectName("GhostButton")
        self.detail_back_btn.setIcon(load_icon("arrow-left.svg"))
        self.detail_back_btn.setIconSize(QSize(14, 14))
        self.detail_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        top_row.addWidget(self.detail_back_btn)
        top_row.addStretch(1)
        outer.addLayout(top_row)

        self.detail_banner_label = QLabel()
        self.detail_banner_label.setObjectName("BannerInfo")
        self.detail_banner_label.setWordWrap(True)
        self.detail_banner_label.hide()
        outer.addWidget(self.detail_banner_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("ScrollContent")
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 6, 18)
        layout.setSpacing(16)

        panel = QFrame()
        panel.setObjectName("DetailPanel")
        p_lay = QHBoxLayout(panel)
        p_lay.setContentsMargins(24, 24, 24, 24)
        p_lay.setSpacing(28)

        self.detail_cover_label = QLabel()
        self.detail_cover_label.setFixedSize(420, 236)
        p_lay.addWidget(self.detail_cover_label, 0, Qt.AlignmentFlag.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(10)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.detail_genre_label = QLabel()
        self.detail_genre_label.setObjectName("GenrePill")
        self.detail_status_slot = QHBoxLayout()
        self.detail_status_slot.setContentsMargins(0, 0, 0, 0)
        self.detail_rating_label = QLabel("No reviews yet")
        self.detail_rating_label.setObjectName("Caption")
        badge_row.addWidget(self.detail_genre_label)
        badge_row.addLayout(self.detail_status_slot)
        badge_row.addSpacing(4)
        badge_row.addWidget(self.detail_rating_label)
        badge_row.addStretch(1)
        info_col.addLayout(badge_row)

        self.detail_title_label = QLabel()
        self.detail_title_label.setObjectName("DetailTitle")
        self.detail_title_label.setWordWrap(True)
        info_col.addWidget(self.detail_title_label)

        self.detail_price_label = QLabel()
        self.detail_price_label.setObjectName("DetailPrice")
        info_col.addWidget(self.detail_price_label)

        divider = QFrame()
        divider.setObjectName("Divider")
        info_col.addWidget(divider)

        self.detail_desc_label = QLabel()
        self.detail_desc_label.setObjectName("Subtitle")
        self.detail_desc_label.setWordWrap(True)
        info_col.addWidget(self.detail_desc_label)

        self.detail_demo_label = QLabel()
        self.detail_demo_label.setObjectName("Caption")
        info_col.addWidget(self.detail_demo_label)

        info_col.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.detail_primary_btn = QPushButton("Add to Cart")
        self.detail_primary_btn.setObjectName("PrimaryButton")
        self.detail_primary_btn.setMinimumHeight(40)
        self.detail_primary_btn.setMinimumWidth(150)
        self.detail_primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.detail_wishlist_btn = QPushButton("Save to Wishlist")
        self.detail_wishlist_btn.setObjectName("GhostButton")
        self.detail_wishlist_btn.setMinimumHeight(40)
        self.detail_wishlist_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.detail_secondary_btn = QPushButton("Remove from Cart")
        self.detail_secondary_btn.setObjectName("DangerGhostButton")
        self.detail_secondary_btn.setMinimumHeight(40)
        self.detail_secondary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.detail_secondary_btn.hide()

        self.detail_trailer_btn = QPushButton("Watch Trailer")
        self.detail_trailer_btn.setObjectName("GhostButton")
        self.detail_trailer_btn.setIcon(load_icon("play.svg"))
        self.detail_trailer_btn.setIconSize(QSize(14, 14))
        self.detail_trailer_btn.setMinimumHeight(40)
        self.detail_trailer_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        btn_row.addWidget(self.detail_primary_btn)
        btn_row.addWidget(self.detail_wishlist_btn)
        btn_row.addWidget(self.detail_secondary_btn)
        btn_row.addWidget(self.detail_trailer_btn)
        btn_row.addStretch(1)
        info_col.addLayout(btn_row)

        p_lay.addLayout(info_col, 1)
        layout.addWidget(panel)

        # Community Reviews panel
        rev_panel = QFrame()
        rev_panel.setObjectName("Card")
        rev_lay = QVBoxLayout(rev_panel)
        rev_lay.setContentsMargins(20, 18, 20, 18)
        rev_lay.setSpacing(12)

        rev_title = QLabel("Community Reviews")
        rev_title.setObjectName("SectionTitle")
        rev_lay.addWidget(rev_title)

        self.review_form_widget = QWidget()
        form_row = QHBoxLayout(self.review_form_widget)
        form_row.setContentsMargins(0, 0, 0, 0)
        form_row.setSpacing(8)
        self.review_rating_combo = QComboBox()
        for stars in (5, 4, 3, 2, 1):
            self.review_rating_combo.addItem(f"{'★' * stars} ({stars})", stars)
        self.review_rating_combo.setMinimumWidth(115)
        self.review_comment_input = QLineEdit()
        self.review_comment_input.setPlaceholderText("Write a short review of this game...")
        self.review_submit_btn = QPushButton("Submit Review")
        self.review_submit_btn.setObjectName("PrimaryButton")
        self.review_submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.review_delete_btn = QPushButton("Delete Mine")
        self.review_delete_btn.setObjectName("DangerGhostButton")
        self.review_delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        form_row.addWidget(self.review_rating_combo)
        form_row.addWidget(self.review_comment_input, 1)
        form_row.addWidget(self.review_submit_btn)
        form_row.addWidget(self.review_delete_btn)
        rev_lay.addWidget(self.review_form_widget)

        self.detail_reviews_hint = QLabel("Own this game to post a verified rating and review.")
        self.detail_reviews_hint.setObjectName("Caption")
        rev_lay.addWidget(self.detail_reviews_hint)

        self.detail_reviews_layout = QVBoxLayout()
        self.detail_reviews_layout.setSpacing(8)
        rev_lay.addLayout(self.detail_reviews_layout)

        layout.addWidget(rev_panel)
        layout.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        return page

    def _build_cart_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        h_text = QVBoxLayout()
        h_text.setSpacing(2)
        title = QLabel("Shopping Cart")
        title.setObjectName("PageTitle")
        self.cart_subtitle_label = QLabel("Review pending games before completing checkout")
        self.cart_subtitle_label.setObjectName("Subtitle")
        h_text.addWidget(title)
        h_text.addWidget(self.cart_subtitle_label)
        header.addLayout(h_text, 1)

        self.clear_cart_btn = QPushButton("Clear Cart")
        self.clear_cart_btn.setObjectName("DangerGhostButton")
        self.clear_cart_btn.setIcon(load_icon("trash-2.svg"))
        self.clear_cart_btn.setIconSize(QSize(14, 14))
        self.clear_cart_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.clear_cart_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.cart_refresh_btn = QPushButton("Refresh")
        self.cart_refresh_btn.setObjectName("GhostButton")
        self.cart_refresh_btn.setIcon(load_icon("refresh-cw.svg"))
        self.cart_refresh_btn.setIconSize(QSize(14, 14))
        self.cart_refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.cart_refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        self.cart_banner_label = QLabel()
        self.cart_banner_label.setObjectName("BannerSuccess")
        self.cart_banner_label.setWordWrap(True)
        self.cart_banner_label.hide()
        layout.addWidget(self.cart_banner_label)

        body = QHBoxLayout()
        body.setSpacing(20)

        # Scrollable cart items list (unlimited rows)
        self.cart_scroll = QScrollArea()
        self.cart_scroll.setWidgetResizable(True)
        self.cart_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        items_inner = QWidget()
        items_inner.setObjectName("ScrollContent")
        items_v = QVBoxLayout(items_inner)
        items_v.setContentsMargins(0, 0, 6, 12)
        items_v.setSpacing(12)

        self.cart_items_layout = QVBoxLayout()
        self.cart_items_layout.setContentsMargins(0, 0, 0, 0)
        self.cart_items_layout.setSpacing(12)
        items_v.addLayout(self.cart_items_layout)

        self.cart_empty_frame, self.cart_empty_btn = self._make_empty_state_with_button(
            "Your cart is empty",
            "Discover new titles in the store and add them here to check out.",
            "Browse Store",
        )
        self.cart_empty_frame.hide()
        items_v.addWidget(self.cart_empty_frame)
        items_v.addStretch(1)

        self.cart_scroll.setWidget(items_inner)
        body.addWidget(self.cart_scroll, 1)

        # Order summary sidebar card
        summary = QFrame()
        summary.setObjectName("SummaryPanel")
        summary.setFixedWidth(296)
        summary.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        sum_lay = QVBoxLayout(summary)
        sum_lay.setContentsMargins(20, 20, 20, 20)
        sum_lay.setSpacing(14)

        sum_title = QLabel("Order Summary")
        sum_title.setObjectName("SectionTitle")
        sum_lay.addWidget(sum_title)

        count_row = QHBoxLayout()
        count_lbl = QLabel("Items")
        count_lbl.setObjectName("Subtitle")
        self.cart_count_value = QLabel("0 games")
        self.cart_count_value.setStyleSheet("font-weight: 600;")
        count_row.addWidget(count_lbl)
        count_row.addStretch(1)
        count_row.addWidget(self.cart_count_value)
        sum_lay.addLayout(count_row)

        sub_row = QHBoxLayout()
        sub_lbl = QLabel("Subtotal")
        sub_lbl.setObjectName("Subtitle")
        self.cart_subtotal_value = QLabel(format_vnd(0))
        self.cart_subtotal_value.setStyleSheet("font-weight: 600;")
        sub_row.addWidget(sub_lbl)
        sub_row.addStretch(1)
        sub_row.addWidget(self.cart_subtotal_value)
        sum_lay.addLayout(sub_row)

        fee_row = QHBoxLayout()
        fee_lbl = QLabel("Service fee")
        fee_lbl.setObjectName("Subtitle")
        fee_val = QLabel(format_vnd(0))
        fee_val.setStyleSheet("color: #34D399; font-weight: 600;")
        fee_row.addWidget(fee_lbl)
        fee_row.addStretch(1)
        fee_row.addWidget(fee_val)
        sum_lay.addLayout(fee_row)

        discount_row = QHBoxLayout()
        discount_lbl = QLabel("Discount")
        discount_lbl.setObjectName("Subtitle")
        self.cart_discount_label = QLabel(format_vnd(0))
        self.cart_discount_label.setStyleSheet("color: #34D399; font-weight: 600;")
        discount_row.addWidget(discount_lbl)
        discount_row.addStretch(1)
        discount_row.addWidget(self.cart_discount_label)
        sum_lay.addLayout(discount_row)

        coupon_lbl = QLabel("Promo Code")
        coupon_lbl.setObjectName("FieldLabel")
        sum_lay.addWidget(coupon_lbl)
        coupon_row = QHBoxLayout()
        coupon_row.setSpacing(6)
        self.coupon_input = QLineEdit()
        self.coupon_input.setPlaceholderText("e.g. WELCOME10")
        self.apply_coupon_btn = QPushButton("Apply")
        self.apply_coupon_btn.setObjectName("GhostButton")
        self.apply_coupon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        coupon_row.addWidget(self.coupon_input, 1)
        coupon_row.addWidget(self.apply_coupon_btn)
        sum_lay.addLayout(coupon_row)

        self.coupon_status_label = QLabel("")
        self.coupon_status_label.setObjectName("Caption")
        self.coupon_status_label.setWordWrap(True)
        self.coupon_status_label.hide()
        sum_lay.addWidget(self.coupon_status_label)

        div = QFrame()
        div.setObjectName("Divider")
        sum_lay.addWidget(div)

        total_lbl = QLabel("Total Due")
        total_lbl.setObjectName("FieldLabel")
        sum_lay.addWidget(total_lbl)
        self.cart_total_label = QLabel(format_vnd(0))
        self.cart_total_label.setObjectName("TotalPrice")
        sum_lay.addWidget(self.cart_total_label)

        pm_lbl = QLabel("Payment Method")
        pm_lbl.setObjectName("FieldLabel")
        sum_lay.addWidget(pm_lbl)

        self.payment_method_combo = QComboBox()
        for method in PAYMENT_METHODS:
            self.payment_method_combo.addItem(method, method)
        sum_lay.addWidget(self.payment_method_combo)

        self.checkout_btn = QPushButton("Complete Checkout")
        self.checkout_btn.setObjectName("PrimaryButton")
        self.checkout_btn.setMinimumHeight(42)
        self.checkout_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sum_lay.addWidget(self.checkout_btn)

        sec_note = QLabel("Payments are processed atomically and move games into your library.")
        sec_note.setObjectName("Caption")
        sec_note.setWordWrap(True)
        sum_lay.addWidget(sec_note)

        body.addWidget(summary, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(body, 1)
        return page

    def _build_profile_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        title = QLabel("Account Profile")
        title.setObjectName("PageTitle")
        sub = QLabel("Manage your display name, email address, and password")
        sub.setObjectName("Subtitle")
        layout.addWidget(title)
        layout.addWidget(sub)

        self.profile_banner_label = QLabel()
        self.profile_banner_label.setObjectName("BannerSuccess")
        self.profile_banner_label.setWordWrap(True)
        self.profile_banner_label.hide()
        layout.addWidget(self.profile_banner_label)

        card = QFrame()
        card.setObjectName("ProfileCard")
        card.setMaximumWidth(660)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(28, 28, 28, 28)
        c_lay.setSpacing(18)

        top = QHBoxLayout()
        top.setSpacing(18)
        self.profile_avatar_label = QLabel()
        self.profile_avatar_label.setFixedSize(84, 84)
        self.profile_avatar_label.setPixmap(
            circular_avatar_pixmap(ASSETS_DIR / "images" / "users" / "avt-user.jpg", 84)
        )
        top.addWidget(self.profile_avatar_label)

        id_col = QVBoxLayout()
        id_col.setSpacing(4)
        self.profile_display_name = QLabel("Player")
        self.profile_display_name.setObjectName("SectionTitle")
        self.profile_display_name.setStyleSheet("font-size: 20px;")
        self.profile_display_email = QLabel("")
        self.profile_display_email.setObjectName("Subtitle")
        id_col.addWidget(self.profile_display_name)
        id_col.addWidget(self.profile_display_email)
        top.addLayout(id_col, 1)
        c_lay.addLayout(top)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        owned_box, self.stat_owned_value = self._make_stat_box("Owned Games")
        cart_box, self.stat_cart_value = self._make_stat_box("In Cart")
        tx_box, self.stat_orders_value = self._make_stat_box("Orders")
        stats_row.addWidget(owned_box, 1)
        stats_row.addWidget(cart_box, 1)
        stats_row.addWidget(tx_box, 1)
        c_lay.addLayout(stats_row)

        analytics_row = QHBoxLayout()
        analytics_row.setSpacing(12)
        spend_box, self.stat_spent_value = self._make_stat_box("Total Spent")
        wish_box, self.stat_wishlist_value = self._make_stat_box("Wishlist")
        genre_box, self.stat_fav_genre_value = self._make_stat_box("Top Genre")
        analytics_row.addWidget(spend_box, 1)
        analytics_row.addWidget(wish_box, 1)
        analytics_row.addWidget(genre_box, 1)
        c_lay.addLayout(analytics_row)

        div = QFrame()
        div.setObjectName("Divider")
        c_lay.addWidget(div)

        lbl_name = QLabel("Full Name")
        lbl_name.setObjectName("FieldLabel")
        c_lay.addWidget(lbl_name)
        self.profile_name_input = QLineEdit()
        c_lay.addWidget(self.profile_name_input)

        lbl_email = QLabel("Email Address")
        lbl_email.setObjectName("FieldLabel")
        c_lay.addWidget(lbl_email)
        self.profile_email_input = QLineEdit()
        c_lay.addWidget(self.profile_email_input)

        lbl_pw = QLabel("New Password (optional)")
        lbl_pw.setObjectName("FieldLabel")
        c_lay.addWidget(lbl_pw)
        self.profile_password_input = QLineEdit()
        self.profile_password_input.setPlaceholderText("Leave blank to keep your current password")
        self.profile_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        c_lay.addWidget(self.profile_password_input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.profile_save_btn = QPushButton("Save Changes")
        self.profile_save_btn.setObjectName("PrimaryButton")
        self.profile_save_btn.setMinimumHeight(40)
        self.profile_save_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.profile_reset_btn = QPushButton("Reset")
        self.profile_reset_btn.setObjectName("GhostButton")
        self.profile_reset_btn.setMinimumHeight(40)
        self.profile_reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        btn_row.addWidget(self.profile_save_btn)
        btn_row.addWidget(self.profile_reset_btn)
        btn_row.addStretch(1)
        c_lay.addLayout(btn_row)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _make_empty_state(self, title: str, subtitle: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("EmptyState")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(32, 40, 32, 40)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        t = QLabel(title)
        t.setObjectName("SectionTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s = QLabel(subtitle)
        s.setObjectName("Subtitle")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(s)
        return frame

    def _make_empty_state_with_button(
        self,
        title: str,
        subtitle: str,
        button_text: str,
    ) -> tuple[QFrame, QPushButton]:
        frame = self._make_empty_state(title, subtitle)
        btn = QPushButton(button_text)
        btn.setObjectName("PrimaryButton")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        frame.layout().addSpacing(8)
        frame.layout().addWidget(btn, 0, Qt.AlignmentFlag.AlignCenter)
        return frame, btn

    def _make_stat_box(self, label: str) -> tuple[QFrame, QLabel]:
        box = QFrame()
        box.setObjectName("StatBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        val = QLabel("0")
        val.setObjectName("StatValue")
        cap = QLabel(label)
        cap.setObjectName("Caption")
        lay.addWidget(val)
        lay.addWidget(cap)
        return box, val

    # ------------------------------------------------------------------
    # Signal Wiring (connected ONCE in __init__)
    # ------------------------------------------------------------------

    def _connect_signals(self) -> None:
        # Auth
        self.login_tab_btn.clicked.connect(lambda: self._switch_auth_tab("login"))
        self.register_tab_btn.clicked.connect(lambda: self._switch_auth_tab("register"))
        self.fill_demo_btn.clicked.connect(self._fill_demo_credentials)
        self.login_submit_btn.clicked.connect(self._handle_login)
        self.login_password_input.returnPressed.connect(self._handle_login)
        self.register_submit_btn.clicked.connect(self._handle_register)
        self.register_password_input.returnPressed.connect(self._handle_register)

        # Sidebar navigation
        self.nav_store_btn.clicked.connect(lambda: self.show_section("store"))
        self.nav_library_btn.clicked.connect(lambda: self.show_section("library"))
        self.nav_wishlist_btn.clicked.connect(lambda: self.show_section("wishlist"))
        self.nav_cart_btn.clicked.connect(lambda: self.show_section("cart"))
        self.nav_orders_btn.clicked.connect(lambda: self.show_section("orders"))
        self.nav_profile_btn.clicked.connect(lambda: self.show_section("profile"))
        self.theme_toggle_btn.clicked.connect(self.toggle_theme)
        self.logout_btn.clicked.connect(self.handle_logout)

        # Store
        self.store_refresh_btn.clicked.connect(self.refresh_store)
        self.store_search_input.textChanged.connect(self.refresh_store)
        self.store_genre_combo.currentIndexChanged.connect(self.refresh_store)
        self.store_sort_combo.currentIndexChanged.connect(self.refresh_store)
        self.store_exclude_owned_cb.toggled.connect(self.refresh_store)

        # Library
        self.library_refresh_btn.clicked.connect(self.refresh_library)
        self.library_search_input.textChanged.connect(self.refresh_library)
        self.library_empty_btn.clicked.connect(lambda: self.show_section("store"))

        # Wishlist
        self.wishlist_refresh_btn.clicked.connect(self.refresh_wishlist)
        self.wishlist_empty_btn.clicked.connect(lambda: self.show_section("store"))

        # Orders
        self.orders_refresh_btn.clicked.connect(self.refresh_orders)
        self.orders_empty_btn.clicked.connect(lambda: self.show_section("store"))

        # Game Detail & Reviews
        self.detail_back_btn.clicked.connect(self._handle_detail_back)
        self.detail_primary_btn.clicked.connect(self._handle_detail_primary_action)
        self.detail_wishlist_btn.clicked.connect(self._handle_detail_wishlist_toggle)
        self.detail_secondary_btn.clicked.connect(self._handle_detail_secondary_action)
        self.detail_trailer_btn.clicked.connect(self._handle_watch_trailer)
        self.review_submit_btn.clicked.connect(self._handle_submit_review)
        self.review_delete_btn.clicked.connect(self._handle_delete_review)

        # Cart & Coupons
        self.clear_cart_btn.clicked.connect(self.handle_clear_cart)
        self.cart_refresh_btn.clicked.connect(self.refresh_cart)
        self.cart_empty_btn.clicked.connect(lambda: self.show_section("store"))
        self.apply_coupon_btn.clicked.connect(self.handle_apply_coupon)
        self.checkout_btn.clicked.connect(self.handle_checkout)

        # Profile
        self.profile_save_btn.clicked.connect(self.handle_profile_save)
        self.profile_reset_btn.clicked.connect(self.reset_profile_form)

    # ------------------------------------------------------------------
    # Resize Handling
    # ------------------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_cart_badge()
        cols = self._compute_grid_columns()
        if cols != self._store_columns:
            self._store_columns = cols
            if self._store_games:
                self._rebuild_game_grid(self.store_grid_layout, self._store_games, cols)
        if cols != self._library_columns:
            self._library_columns = cols
            if self._library_games:
                self._rebuild_game_grid(self.library_grid_layout, self._library_games, cols)

    def _compute_grid_columns(self) -> int:
        available = max(320, self.width() - 244 - 60)
        return max(2, min(4, (available + 18) // (GameCard.COVER_WIDTH + 20)))

    def _position_cart_badge(self) -> None:
        if not hasattr(self, "cart_badge_label") or not hasattr(self, "nav_cart_btn"):
            return
        self.cart_badge_label.adjustSize()
        bw = max(20, self.cart_badge_label.width())
        bh = max(18, self.cart_badge_label.height())
        x = self.nav_cart_btn.width() - bw - 10
        y = (self.nav_cart_btn.height() - bh) // 2
        self.cart_badge_label.setGeometry(x, y, bw, bh)

    # ------------------------------------------------------------------
    # Banner helpers
    # ------------------------------------------------------------------

    def _set_banner(self, label: QLabel, text: str, kind: str = "error") -> None:
        object_map = {
            "error": "BannerError",
            "success": "BannerSuccess",
            "info": "BannerInfo",
        }
        if not text:
            label.hide()
            return
        label.setObjectName(object_map.get(kind, "BannerInfo"))
        label.style().unpolish(label)
        label.style().polish(label)
        label.setText(text)
        label.show()

    # ------------------------------------------------------------------
    # Auth Flow
    # ------------------------------------------------------------------

    def _switch_auth_tab(self, tab: str) -> None:
        is_login = tab == "login"
        self.login_tab_btn.setProperty("active", is_login)
        self.register_tab_btn.setProperty("active", not is_login)
        for btn in (self.login_tab_btn, self.register_tab_btn):
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.auth_stack.setCurrentIndex(0 if is_login else 1)
        self._set_banner(self.auth_error_label, "")

    def _fill_demo_credentials(self) -> None:
        self._switch_auth_tab("login")
        self.login_email_input.setText(DEMO_EMAIL)
        self.login_password_input.setText(DEMO_PASSWORD)
        self._set_banner(self.auth_error_label, "")

    def _handle_login(self) -> None:
        email = self.login_email_input.text().strip()
        password = self.login_password_input.text()
        if not email or not password:
            self._set_banner(self.auth_error_label, "Please enter both your email and password.")
            return
        try:
            user = self.api.login(email, password)
        except ApiError as exc:
            self._set_banner(self.auth_error_label, exc.message, kind="error")
            return
        self._enter_authenticated_shell(user)

    def _handle_register(self) -> None:
        name = self.register_name_input.text().strip()
        email = self.register_email_input.text().strip()
        password = self.register_password_input.text()
        if not name or not email or not password:
            self._set_banner(
                self.auth_error_label,
                "Please fill in your name, email address, and password.",
            )
            return
        if len(password) < 6:
            self._set_banner(
                self.auth_error_label,
                "Password must be at least 6 characters long.",
            )
            return
        try:
            user = self.api.register(name, email, password)
        except ApiError as exc:
            self._set_banner(self.auth_error_label, exc.message, kind="error")
            return
        self._enter_authenticated_shell(user)

    def _enter_authenticated_shell(self, user: User) -> None:
        self._current_user = user
        self._known_genres.clear()
        self._set_banner(self.auth_error_label, "")
        self.login_password_input.clear()
        self.register_password_input.clear()

        # Reset filter widgets silently so no redundant API calls fire
        self.store_search_input.blockSignals(True)
        self.store_genre_combo.blockSignals(True)
        self.store_sort_combo.blockSignals(True)
        self.store_exclude_owned_cb.blockSignals(True)
        self.library_search_input.blockSignals(True)
        self.store_search_input.clear()
        self.store_genre_combo.clear()
        self.store_genre_combo.addItem("All Genres", "")
        self.store_sort_combo.setCurrentIndex(0)
        self.store_exclude_owned_cb.setChecked(False)
        self.library_search_input.clear()
        self.store_search_input.blockSignals(False)
        self.store_genre_combo.blockSignals(False)
        self.store_sort_combo.blockSignals(False)
        self.store_exclude_owned_cb.blockSignals(False)
        self.library_search_input.blockSignals(False)

        self._applied_coupon_code = ""
        self._applied_discount = 0
        self.coupon_input.clear()
        self.coupon_status_label.hide()

        self._update_user_chrome(user)
        self.reset_profile_form()
        self._set_banner(self.store_banner_label, "")
        self._set_banner(self.library_banner_label, "")
        self._set_banner(self.wishlist_banner_label, "")
        self._set_banner(self.orders_banner_label, "")
        self._set_banner(self.cart_banner_label, "")
        self._set_banner(self.profile_banner_label, "")

        self.root_stack.setCurrentWidget(self.shell_page)
        self.refresh_all_data()
        self.show_section("store", refresh=False)
        self._position_cart_badge()

    def handle_logout(self) -> None:
        """Clear session state and return cleanly to the authentication screen."""
        self.api.logout()
        self._current_user = None
        self._store_games = []
        self._library_games = []
        self._wishlist_items = []
        self._orders = []
        self._cart_items = []
        self._cart_total = 0
        self._applied_coupon_code = ""
        self._applied_discount = 0
        self._completed_orders_count = 0
        self._selected_game = None
        self._known_genres.clear()

        _clear_layout(self.store_grid_layout)
        _clear_layout(self.library_grid_layout)
        _clear_layout(self.wishlist_items_layout)
        _clear_layout(self.orders_items_layout)
        _clear_layout(self.cart_items_layout)
        _clear_layout(self.detail_reviews_layout)
        self._update_cart_badge(0)

        self.login_password_input.clear()
        self.register_name_input.clear()
        self.register_email_input.clear()
        self.register_password_input.clear()
        self.profile_password_input.clear()
        self.coupon_input.clear()
        self.coupon_status_label.hide()
        self._set_banner(self.auth_error_label, "")
        self._set_banner(self.store_banner_label, "")
        self._set_banner(self.library_banner_label, "")
        self._set_banner(self.wishlist_banner_label, "")
        self._set_banner(self.orders_banner_label, "")
        self._set_banner(self.cart_banner_label, "")
        self._set_banner(self.profile_banner_label, "")
        self._switch_auth_tab("login")
        self.root_stack.setCurrentWidget(self.auth_page)

    def _update_user_chrome(self, user: User) -> None:
        self.sidebar_user_name.setText(user.name)
        email_metrics = self.sidebar_user_email.fontMetrics()
        elided_email = email_metrics.elidedText(user.email, Qt.TextElideMode.ElideRight, 150)
        self.sidebar_user_email.setText(elided_email)
        self.sidebar_user_email.setToolTip(user.email)
        self.profile_display_name.setText(user.name)
        self.profile_display_email.setText(user.email)

    def _update_cart_badge(self, count: int) -> None:
        self.cart_badge_label.setText(str(count))
        self.cart_badge_label.setVisible(count > 0)
        self._position_cart_badge()
        self.stat_cart_value.setText(str(count))

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def toggle_theme(self) -> None:
        """Toggle between the default dark palette and the high-contrast light palette."""
        if self._theme_mode == "dark":
            self._theme_mode = "light"
            self.setStyleSheet(LIGHT_THEME_QSS)
            self.theme_toggle_btn.setText("  Dark Theme")
        else:
            self._theme_mode = "dark"
            self.setStyleSheet(DARK_THEME_QSS)
            self.theme_toggle_btn.setText("  Light Theme")

    def _set_active_nav(self, section: str) -> None:
        mapping = {
            "store": self.nav_store_btn,
            "library": self.nav_library_btn,
            "wishlist": self.nav_wishlist_btn,
            "cart": self.nav_cart_btn,
            "orders": self.nav_orders_btn,
            "profile": self.nav_profile_btn,
        }
        for key, btn in mapping.items():
            btn.setProperty("active", key == section)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def show_section(self, section: str, *, refresh: bool = True) -> None:
        """Switch the main content stack to the requested section."""
        self._active_section = section
        if section in ("store", "library", "wishlist", "cart"):
            self._last_list_section = section
        self._set_active_nav(section)

        if section == "store":
            self.pages_stack.setCurrentWidget(self.store_page)
            if refresh:
                self.refresh_store()
        elif section == "library":
            self.pages_stack.setCurrentWidget(self.library_page)
            if refresh:
                self.refresh_library()
        elif section == "wishlist":
            self.pages_stack.setCurrentWidget(self.wishlist_page)
            if refresh:
                self.refresh_wishlist()
        elif section == "cart":
            self.pages_stack.setCurrentWidget(self.cart_page)
            if refresh:
                self.refresh_cart()
        elif section == "orders":
            self.pages_stack.setCurrentWidget(self.orders_page)
            if refresh:
                self.refresh_orders()
        elif section == "profile":
            self.pages_stack.setCurrentWidget(self.profile_page)
            self._update_profile_stats()
            if refresh:
                self.reset_profile_form()

    def refresh_all_data(self) -> None:
        """Load store catalog, library, wishlist, cart, and order history for the session."""
        self.refresh_store()
        self.refresh_library()
        self.refresh_wishlist()
        self.refresh_cart()
        self._refresh_transaction_count()

    def _refresh_transaction_count(self) -> None:
        if not self.api.token:
            self._completed_orders_count = 0
            self._orders = []
            self._update_profile_stats()
            return
        try:
            txs = self.api.get_transactions()
            self._orders = txs
            self._completed_orders_count = sum(1 for t in txs if t.status == "completed")
        except ApiError:
            self._completed_orders_count = len(self._library_games)
        self._update_profile_stats()

    def _update_profile_stats(self) -> None:
        self.stat_owned_value.setText(str(len(self._library_games)))
        self.stat_cart_value.setText(str(len(self._cart_items)))
        self.stat_orders_value.setText(str(self._completed_orders_count))
        self.stat_wishlist_value.setText(str(len(self._wishlist_items)))

        get_stats = getattr(self.api, "get_user_stats", None)
        if callable(get_stats) and self.api.token:
            try:
                stats = get_stats()
                self.stat_spent_value.setText(format_vnd(stats.total_spent))
                self.stat_wishlist_value.setText(str(stats.wishlist_count))
                self.stat_fav_genre_value.setText(stats.favorite_genre or "—")
                return
            except ApiError:
                pass
        total = sum(g.price for g in self._library_games)
        self.stat_spent_value.setText(format_vnd(total))
        fav = self._library_games[0].genre if self._library_games else "—"
        self.stat_fav_genre_value.setText(fav)

    # ------------------------------------------------------------------
    # Store & Library
    # ------------------------------------------------------------------

    def refresh_store(self) -> None:
        """Fetch and render the store catalog using current filters."""
        q = self.store_search_input.text().strip()
        genre = str(self.store_genre_combo.currentData() or "")
        sort = str(self.store_sort_combo.currentData() or "")
        exclude_owned = self.store_exclude_owned_cb.isChecked()
        try:
            if sort:
                games = self.api.list_games(
                    q=q, genre=genre, exclude_owned=exclude_owned, sort=sort
                )
            else:
                games = self.api.list_games(q=q, genre=genre, exclude_owned=exclude_owned)
        except TypeError:
            games = self.api.list_games(q=q, genre=genre, exclude_owned=exclude_owned)
        except ApiError as exc:
            self._set_banner(self.store_banner_label, exc.message, kind="error")
            return

        self._set_banner(self.store_banner_label, "")
        self._store_games = games
        self._merge_genres([g.genre for g in games if g.genre])

        count = len(games)
        label = "title" if count == 1 else "titles"
        suffix = " (excluding owned)" if exclude_owned else ""
        self.store_subtitle_label.setText(f"{count} {label} available{suffix}")

        cols = self._compute_grid_columns()
        self._store_columns = cols
        self._rebuild_game_grid(self.store_grid_layout, games, cols)
        self.store_grid_container.setVisible(bool(games))
        self.store_empty_frame.setVisible(not games)

    def _merge_genres(self, genres: list[str]) -> None:
        new_genres = {g.strip() for g in genres if g.strip()} - self._known_genres
        if not new_genres:
            return
        self._known_genres.update(new_genres)
        current_data = str(self.store_genre_combo.currentData() or "")
        self.store_genre_combo.blockSignals(True)
        self.store_genre_combo.clear()
        self.store_genre_combo.addItem("All Genres", "")
        for g in sorted(self._known_genres):
            self.store_genre_combo.addItem(g, g)
        idx = self.store_genre_combo.findData(current_data)
        self.store_genre_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.store_genre_combo.blockSignals(False)

    def refresh_library(self) -> None:
        """Fetch and render the user's owned game library."""
        if not self.api.token:
            return
        q = self.library_search_input.text().strip()
        try:
            games = self.api.get_library(q=q)
        except ApiError as exc:
            self._set_banner(self.library_banner_label, exc.message, kind="error")
            return

        self._set_banner(self.library_banner_label, "")
        self._library_games = games
        count = len(games)
        noun = "game" if count == 1 else "games"
        self.library_subtitle_label.setText(f"{count} owned {noun} in your personal library")

        cols = self._compute_grid_columns()
        self._library_columns = cols
        self._rebuild_game_grid(self.library_grid_layout, games, cols)
        self.library_grid_container.setVisible(bool(games))
        self.library_empty_frame.setVisible(not games)
        self._update_profile_stats()

    def refresh_wishlist(self) -> None:
        """Fetch and render saved wishlist items."""
        get_wishlist = getattr(self.api, "get_wishlist", None)
        if not callable(get_wishlist) or not self.api.token:
            return
        try:
            items = get_wishlist()
        except ApiError as exc:
            self._set_banner(self.wishlist_banner_label, exc.message, kind="error")
            return

        self._set_banner(self.wishlist_banner_label, "")
        self._wishlist_items = items
        count = len(items)
        noun = "game" if count == 1 else "games"
        self.wishlist_subtitle_label.setText(f"{count} saved {noun} in your wishlist")
        _clear_layout(self.wishlist_items_layout)
        for item in items:
            row = WishlistItemRow(item)
            row.move_to_cart_clicked.connect(self.handle_move_wishlist_to_cart)
            row.remove_clicked.connect(self.handle_remove_from_wishlist)
            row.open_clicked.connect(self.open_game_detail)
            self.wishlist_items_layout.addWidget(row)
        self.wishlist_empty_frame.setVisible(count == 0)
        self._update_profile_stats()

    def handle_move_wishlist_to_cart(self, game_id: int) -> None:
        mover = getattr(self.api, "move_wishlist_to_cart", None)
        if not callable(mover):
            return
        try:
            mover(game_id)
        except ApiError as exc:
            self._set_banner(self.wishlist_banner_label, exc.message, kind="error")
            return
        self._set_banner(self.wishlist_banner_label, "Moved game to your cart.", kind="success")
        self.refresh_wishlist()
        self.refresh_cart()
        self.refresh_store()

    def handle_remove_from_wishlist(self, game_id: int) -> None:
        remover = getattr(self.api, "remove_from_wishlist", None)
        if not callable(remover):
            return
        try:
            remover(game_id)
        except ApiError as exc:
            self._set_banner(self.wishlist_banner_label, exc.message, kind="error")
            return
        self._set_banner(self.wishlist_banner_label, "Removed game from wishlist.", kind="info")
        self.refresh_wishlist()
        self.refresh_store()

    def refresh_orders(self) -> None:
        """Fetch and render the user's transaction history."""
        if not self.api.token:
            return
        try:
            txs = self.api.get_transactions()
        except ApiError as exc:
            self._set_banner(self.orders_banner_label, exc.message, kind="error")
            return

        self._set_banner(self.orders_banner_label, "")
        self._orders = txs
        self._completed_orders_count = sum(1 for t in txs if t.status == "completed")
        noun = "order" if len(txs) == 1 else "orders"
        self.orders_subtitle_label.setText(f"{len(txs)} {noun} recorded on your account")
        _clear_layout(self.orders_items_layout)
        for tx in txs:
            row = OrderHistoryRow(tx)
            row.receipt_clicked.connect(self.open_receipt_dialog)
            self.orders_items_layout.addWidget(row)
        self.orders_empty_frame.setVisible(len(txs) == 0)
        self._update_profile_stats()

    def open_receipt_dialog(self, tx_id: int) -> None:
        """Display the Markdown receipt in a dialog with one-click clipboard copy."""
        getter = getattr(self.api, "get_receipt_markdown", None)
        if not callable(getter):
            return
        try:
            md_text = getter(tx_id)
        except ApiError as exc:
            self._set_banner(self.orders_banner_label, exc.message, kind="error")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Receipt #{tx_id}")
        dialog.resize(520, 380)
        lay = QVBoxLayout(dialog)
        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setPlainText(md_text)
        lay.addWidget(editor, 1)
        btns = QHBoxLayout()
        copy_btn = QPushButton("Copy Markdown")
        copy_btn.setObjectName("PrimaryButton")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(md_text))
        close_btn = QPushButton("Close")
        close_btn.setObjectName("GhostButton")
        close_btn.clicked.connect(dialog.accept)
        btns.addStretch(1)
        btns.addWidget(copy_btn)
        btns.addWidget(close_btn)
        lay.addLayout(btns)
        dialog.exec()

    def _rebuild_game_grid(self, grid: QGridLayout, games: list[Game], columns: int) -> None:
        _clear_layout(grid)
        for index, game in enumerate(games):
            row = index // columns
            col = index % columns
            card = GameCard(game)
            card.clicked.connect(self.open_game_detail)
            grid.addWidget(card, row, col)

    # ------------------------------------------------------------------
    # Game Detail
    # ------------------------------------------------------------------

    def open_game_detail(self, game_id: int) -> None:
        """Load and show full game details."""
        try:
            game = self.api.get_game(game_id)
        except ApiError as exc:
            target = (
                self.library_banner_label
                if self._active_section == "library"
                else self.store_banner_label
            )
            self._set_banner(target, exc.message, kind="error")
            return

        self._set_banner(self.detail_banner_label, "")
        self._selected_game = game
        self._render_detail(game)
        self.pages_stack.setCurrentWidget(self.detail_page)

    def _render_detail(self, game: Game) -> None:
        self.detail_cover_label.setPixmap(load_game_pixmap(game, 420, 236, radius=12))
        self.detail_title_label.setText(game.name)
        self.detail_genre_label.setText(game.genre)
        self.detail_desc_label.setText(game.description)
        if game.review_count > 0 and game.average_rating is not None:
            self.detail_rating_label.setText(
                f"★ {game.average_rating:.1f} / 5 ({game.review_count} reviews)"
            )
        else:
            self.detail_rating_label.setText("No reviews yet")

        _clear_layout(self.detail_status_slot)
        badge = build_status_badge(game, show_available=True)
        if badge is not None:
            self.detail_status_slot.addWidget(badge)

        if game.owned:
            self.detail_price_label.setText("In Your Library")
            self.detail_price_label.setStyleSheet("color: #34D399;")
            self.detail_primary_btn.setText("Play Game")
            self.detail_primary_btn.setIcon(load_icon("play.svg"))
            self.detail_secondary_btn.hide()
            self.detail_wishlist_btn.hide()
        elif game.in_cart:
            self.detail_price_label.setText(format_vnd(game.price))
            self.detail_price_label.setStyleSheet("")
            self.detail_primary_btn.setText("In Cart — View Cart")
            self.detail_primary_btn.setIcon(load_icon("shopping-cart.svg"))
            self.detail_secondary_btn.show()
            self.detail_wishlist_btn.hide()
        else:
            self.detail_price_label.setText(format_vnd(game.price))
            self.detail_price_label.setStyleSheet("")
            self.detail_primary_btn.setText("Add to Cart")
            self.detail_primary_btn.setIcon(load_icon("shopping-cart.svg"))
            self.detail_secondary_btn.hide()
            self.detail_wishlist_btn.show()
            self.detail_wishlist_btn.setText(
                "♥ Remove Wishlist" if game.wishlisted else "♡ Save to Wishlist"
            )

        self.detail_primary_btn.setIconSize(QSize(16, 16))
        self.detail_demo_label.setText(
            f"Demo package: {game.demo_file}" if game.demo_file else "No demo archive listed"
        )
        self.detail_trailer_btn.setVisible(_is_safe_http_url(game.videos))
        self.review_form_widget.setVisible(game.owned and bool(self.api.token))
        self.detail_reviews_hint.setVisible(not game.owned)
        self._load_detail_reviews(game.id)

    def _load_detail_reviews(self, game_id: int) -> None:
        _clear_layout(self.detail_reviews_layout)
        getter = getattr(self.api, "get_reviews", None)
        if not callable(getter):
            return
        try:
            reviews, avg, count = getter(game_id)
        except ApiError:
            return
        if count > 0 and avg is not None:
            self.detail_rating_label.setText(f"★ {avg:.1f} / 5 ({count} reviews)")
        else:
            self.detail_rating_label.setText("No reviews yet")

        has_own = False
        uid = self._current_user.id if self._current_user else None
        for rev in reviews:
            if uid is not None and rev.user_id == uid:
                has_own = True
            self.detail_reviews_layout.addWidget(ReviewRow(rev))
        self.review_delete_btn.setVisible(has_own)
        if not reviews:
            empty = QLabel("Be the first owner to review this title.")
            empty.setObjectName("Caption")
            self.detail_reviews_layout.addWidget(empty)

    def _handle_detail_wishlist_toggle(self) -> None:
        game = self._selected_game
        if game is None or game.owned:
            return
        try:
            if game.wishlisted:
                remover = getattr(self.api, "remove_from_wishlist", None)
                if callable(remover):
                    remover(game.id)
                game.wishlisted = False
                self._set_banner(
                    self.detail_banner_label,
                    f"Removed '{game.name}' from wishlist.",
                    kind="info",
                )
            else:
                adder = getattr(self.api, "add_to_wishlist", None)
                if callable(adder):
                    adder(game.id)
                game.wishlisted = True
                self._set_banner(
                    self.detail_banner_label,
                    f"Saved '{game.name}' to your wishlist.",
                    kind="success",
                )
        except ApiError as exc:
            self._set_banner(self.detail_banner_label, exc.message, kind="error")
            return
        self._render_detail(game)
        self.refresh_wishlist()
        self.refresh_store()

    def _handle_submit_review(self) -> None:
        game = self._selected_game
        submitter = getattr(self.api, "submit_review", None)
        if game is None or not game.owned or not callable(submitter):
            return
        rating = int(self.review_rating_combo.currentData() or 5)
        comment = self.review_comment_input.text().strip()
        try:
            submitter(game.id, rating, comment)
        except ApiError as exc:
            self._set_banner(self.detail_banner_label, exc.message, kind="error")
            return
        self.review_comment_input.clear()
        self._set_banner(self.detail_banner_label, "Review saved!", kind="success")
        self._load_detail_reviews(game.id)
        self.refresh_store()

    def _handle_delete_review(self) -> None:
        game = self._selected_game
        deleter = getattr(self.api, "delete_review", None)
        if game is None or not callable(deleter):
            return
        try:
            deleter(game.id)
        except ApiError as exc:
            self._set_banner(self.detail_banner_label, exc.message, kind="error")
            return
        self._set_banner(self.detail_banner_label, "Your review was deleted.", kind="info")
        self._load_detail_reviews(game.id)
        self.refresh_store()

    def _handle_detail_back(self) -> None:
        self.show_section(self._last_list_section, refresh=True)

    def _handle_detail_primary_action(self) -> None:
        game = self._selected_game
        if game is None:
            return
        if game.owned:
            self._launch_game_dialog(game)
            return
        if game.in_cart:
            self.show_section("cart", refresh=True)
            return

        try:
            self.api.add_to_cart(game.id)
        except ApiError as exc:
            self._set_banner(self.detail_banner_label, exc.message, kind="error")
            return

        game.in_cart = True
        self._render_detail(game)
        self._set_banner(
            self.detail_banner_label,
            f"Added '{game.name}' to your cart.",
            kind="success",
        )
        self.refresh_cart()
        self.refresh_store()

    def _handle_detail_secondary_action(self) -> None:
        game = self._selected_game
        if game is None or not game.in_cart:
            return
        try:
            self.api.remove_from_cart(game.id)
        except ApiError as exc:
            self._set_banner(self.detail_banner_label, exc.message, kind="error")
            return

        game.in_cart = False
        self._render_detail(game)
        self._set_banner(
            self.detail_banner_label,
            f"Removed '{game.name}' from your cart.",
            kind="info",
        )
        self.refresh_cart()
        self.refresh_store()

    def _launch_game_dialog(self, game: Game) -> None:
        message = (
            f"{game.name} is ready in your library.\n\n"
            f"Demo package: {game.demo_file or 'N/A'}"
        )
        if _is_safe_http_url(game.videos):
            message += "\n\nUse 'Watch Trailer' to open the official trailer in your browser."
        self._set_banner(self.detail_banner_label, f"Launching {game.name}...", kind="success")
        QMessageBox.information(self, f"Play {game.name}", message)

    def _handle_watch_trailer(self) -> None:
        game = self._selected_game
        if game is None or not _is_safe_http_url(game.videos):
            self._set_banner(
                self.detail_banner_label,
                "No valid http/https trailer URL is available for this game.",
                kind="error",
            )
            return
        QDesktopServices.openUrl(QUrl(game.videos.strip()))

    # ------------------------------------------------------------------
    # Cart & Checkout
    # ------------------------------------------------------------------

    def refresh_cart(self) -> None:
        """Fetch and render all pending cart items (unlimited rows)."""
        if not self.api.token:
            return
        try:
            items, total = self.api.get_cart()
        except ApiError as exc:
            self._set_banner(self.cart_banner_label, exc.message, kind="error")
            return

        self._cart_items = items
        self._cart_total = total
        count = len(items)
        noun = "game" if count == 1 else "games"
        if count == 0:
            self._applied_coupon_code = ""
            self._applied_discount = 0
            self.coupon_status_label.hide()

        net_total = max(0, total - self._applied_discount)
        self.cart_subtitle_label.setText(f"{count} pending {noun} ready for checkout")
        self.cart_count_value.setText(f"{count} {noun}")
        self.cart_subtotal_value.setText(format_vnd(total))
        self.cart_discount_label.setText(
            f"-{format_vnd(self._applied_discount)}"
            if self._applied_discount > 0
            else format_vnd(0)
        )
        self.cart_total_label.setText(format_vnd(net_total))
        self.clear_cart_btn.setEnabled(count > 0)
        self.checkout_btn.setEnabled(count > 0)
        self._update_cart_badge(count)

        _clear_layout(self.cart_items_layout)
        for item in items:
            row = CartItemRow(item)
            row.remove_clicked.connect(self.handle_remove_from_cart)
            row.open_clicked.connect(self.open_game_detail)
            self.cart_items_layout.addWidget(row)

        self.cart_empty_frame.setVisible(count == 0)

    def handle_clear_cart(self) -> None:
        """Remove all pending items from the user's cart."""
        clearer = getattr(self.api, "clear_cart", None)
        if not callable(clearer) or not self._cart_items:
            return
        try:
            cleared = clearer()
        except ApiError as exc:
            self._set_banner(self.cart_banner_label, exc.message, kind="error")
            return
        self._applied_coupon_code = ""
        self._applied_discount = 0
        self.coupon_input.clear()
        self.coupon_status_label.hide()
        self._set_banner(
            self.cart_banner_label,
            f"Cleared {cleared} item(s) from your cart.",
            kind="info",
        )
        self.refresh_cart()
        self.refresh_store()

    def handle_apply_coupon(self) -> None:
        """Validate a promo code against the current cart and preview the discount."""
        validator = getattr(self.api, "validate_coupon", None)
        code = self.coupon_input.text().strip()
        if not code:
            self._applied_coupon_code = ""
            self._applied_discount = 0
            self.coupon_status_label.hide()
            self.refresh_cart()
            return
        if not callable(validator):
            return
        try:
            quote = validator(code)
        except ApiError as exc:
            self._applied_coupon_code = ""
            self._applied_discount = 0
            self.coupon_status_label.setText(exc.message)
            self.coupon_status_label.setStyleSheet("color: #F87171;")
            self.coupon_status_label.show()
            self.refresh_cart()
            return
        self._applied_coupon_code = quote.code
        self._applied_discount = quote.discount_amount
        self.coupon_status_label.setText(
            f"Applied {quote.code}: -{format_vnd(quote.discount_amount)}"
        )
        self.coupon_status_label.setStyleSheet("color: #34D399;")
        self.coupon_status_label.show()
        self.cart_discount_label.setText(f"-{format_vnd(quote.discount_amount)}")
        self.cart_total_label.setText(format_vnd(quote.final_total))

    def handle_remove_from_cart(self, game_id: int) -> None:
        """Remove a pending game from the cart and refresh dependent views."""
        try:
            self.api.remove_from_cart(game_id)
        except ApiError as exc:
            self._set_banner(self.cart_banner_label, exc.message, kind="error")
            return

        self._applied_coupon_code = ""
        self._applied_discount = 0
        self.coupon_status_label.hide()
        self._set_banner(self.cart_banner_label, "Removed item from your cart.", kind="info")
        self.refresh_cart()
        self.refresh_store()

    def handle_checkout(self) -> None:
        """Execute atomic checkout for all pending cart items."""
        if not self._cart_items:
            self._set_banner(self.cart_banner_label, "Your cart is empty.", kind="error")
            return
        method = str(
            self.payment_method_combo.currentData()
            or self.payment_method_combo.currentText()
        )
        try:
            if self._applied_coupon_code:
                result = self.api.checkout(method, coupon_code=self._applied_coupon_code)
            else:
                result = self.api.checkout(method)
        except TypeError:
            result = self.api.checkout(method)
        except ApiError as exc:
            self._set_banner(self.cart_banner_label, exc.message, kind="error")
            return

        count = len(result.completed_game_ids)
        noun = "game" if count == 1 else "games"
        coupon_note = (
            f" (coupon {result.coupon_code}: -{format_vnd(result.discount_amount)})"
            if getattr(result, "coupon_code", "")
            else ""
        )
        self._applied_coupon_code = ""
        self._applied_discount = 0
        self.coupon_input.clear()
        self.coupon_status_label.hide()
        self._set_banner(
            self.cart_banner_label,
            f"Checkout complete! Purchased {count} {noun} for {format_vnd(result.total_paid)} "
            f"via {method}{coupon_note}. Your games are now in your Library.",
            kind="success",
        )
        self.refresh_cart()
        self.refresh_library()
        self.refresh_wishlist()
        self.refresh_store()
        self._refresh_transaction_count()

    # ------------------------------------------------------------------
    # Profile
    # ------------------------------------------------------------------

    def reset_profile_form(self) -> None:
        """Populate profile inputs with the current user's saved values."""
        user = self._current_user
        if user is None:
            return
        self.profile_name_input.setText(user.name)
        self.profile_email_input.setText(user.email)
        self.profile_password_input.clear()
        self._set_banner(self.profile_banner_label, "")

    def handle_profile_save(self) -> None:
        """Submit profile updates to PUT /api/users/me."""
        name = self.profile_name_input.text().strip()
        email = self.profile_email_input.text().strip()
        new_password = self.profile_password_input.text()
        if not name or not email:
            self._set_banner(
                self.profile_banner_label,
                "Name and email address cannot be empty.",
                kind="error",
            )
            return
        if new_password and len(new_password) < 6:
            self._set_banner(
                self.profile_banner_label,
                "New password must be at least 6 characters long.",
                kind="error",
            )
            return

        try:
            updated = self.api.update_profile(
                name=name,
                email=email,
                password=new_password if new_password else None,
            )
        except ApiError as exc:
            self._set_banner(self.profile_banner_label, exc.message, kind="error")
            return

        self._current_user = updated
        self._update_user_chrome(updated)
        self.profile_password_input.clear()
        self._set_banner(
            self.profile_banner_label,
            "Profile updated successfully.",
            kind="success",
        )
