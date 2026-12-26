"""Stage 3 tests: desktop UX for sorting, wishlist, reviews, coupons, orders, stats, themes."""

from __future__ import annotations

import os
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QDialog
from werkzeug.serving import make_server

from client.api_client import ApiClient
from client.ui.main_window import MainWindow
from server.app import create_app


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def live_api_url(tmp_path: Path):
    db_path = tmp_path / "stage3_ui.db"
    flask_app = create_app(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SECRET_KEY": "stage3-ui-secret",
            "SEED_DEMO_DATA": True,
            "AUTH_RATE_LIMIT": 1000,
        }
    )
    server = make_server("127.0.0.1", 0, flask_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        flask_app.extensions["db"].close()


def test_desktop_ux_full_controls_against_real_api(
    qapp: QApplication,
    live_api_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    api = ApiClient(base_url=live_api_url)
    win = MainWindow(api_client=api)

    # Register fresh user
    win.register_tab_btn.click()
    win.register_name_input.setText("UX Tester")
    win.register_email_input.setText("ux@example.com")
    win.register_password_input.setText("pass1234")
    win.register_submit_btn.click()
    assert win.root_stack.currentWidget() is win.shell_page

    # Store sort by price ascending
    win.store_sort_combo.setCurrentIndex(win.store_sort_combo.findData("price_asc"))
    first_card = win.store_grid_layout.itemAt(0).widget()
    assert first_card.game.price == 990000

    # Save game 3 to wishlist from detail page
    win.open_game_detail(3)
    win.detail_wishlist_btn.click()
    assert "Remove Wishlist" in win.detail_wishlist_btn.text()

    # Open Wishlist page -> move game 3 to cart
    win.nav_wishlist_btn.click()
    assert win.pages_stack.currentWidget() is win.wishlist_page
    assert win.wishlist_items_layout.count() == 1
    win.wishlist_items_layout.itemAt(0).widget().move_btn.click()
    assert win.wishlist_items_layout.count() == 0
    assert win.cart_badge_label.text() == "1"

    # Cart: apply invalid coupon, then WELCOME10, then check out
    win.nav_cart_btn.click()
    win.coupon_input.setText("EXPIRED50")
    win.apply_coupon_btn.click()
    assert "expired" in win.coupon_status_label.text().lower()

    win.coupon_input.setText("WELCOME10")
    win.apply_coupon_btn.click()
    assert "Applied WELCOME10" in win.coupon_status_label.text()
    assert "891,000 VND" in win.cart_total_label.text()

    win.checkout_btn.click()
    assert "WELCOME10" in win.cart_banner_label.text()
    assert win.cart_items_layout.count() == 0

    # Submit and delete review on newly purchased game 3
    win.open_game_detail(3)
    assert not win.review_form_widget.isHidden()
    win.review_comment_input.setText("Awesome combat!")
    win.review_submit_btn.click()
    assert "saved" in win.detail_banner_label.text().lower()
    assert not win.review_delete_btn.isHidden()
    win.review_delete_btn.click()
    assert win.review_delete_btn.isHidden()

    # Orders page lists completed transaction and opens receipt dialog
    win.nav_orders_btn.click()
    assert win.orders_items_layout.count() == 1
    win.orders_items_layout.itemAt(0).widget().receipt_btn.click()

    # Profile analytics reflect real spending (891,000 VND)
    win.nav_profile_btn.click()
    assert "891,000 VND" in win.stat_spent_value.text()
    assert win.stat_fav_genre_value.text() == "Action"

    # Clear cart button works on newly added item
    win.open_game_detail(2)
    win.detail_primary_btn.click()
    win.nav_cart_btn.click()
    assert win.cart_items_layout.count() == 1
    win.clear_cart_btn.click()
    assert win.cart_items_layout.count() == 0

    # Theme toggle Dark <-> Light
    assert "Light Theme" in win.theme_toggle_btn.text()
    win.theme_toggle_btn.click()
    assert "Dark Theme" in win.theme_toggle_btn.text()
    win.theme_toggle_btn.click()
    assert "Light Theme" in win.theme_toggle_btn.text()

    win.close()
