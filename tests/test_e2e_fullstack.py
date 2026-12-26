"""Live full-stack E2E test: real threaded Flask server + ApiClient + offscreen PySide6 UI."""

from __future__ import annotations

import os
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
import requests
from PySide6.QtWidgets import QApplication
from werkzeug.serving import make_server

from client.api_client import ApiClient
from client.ui.main_window import MainWindow
from server.app import create_app


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_fullstack_register_wishlist_coupon_checkout_review_password_rotate_logout(
    qapp: QApplication,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "e2e.db"
    flask_app = create_app(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SECRET_KEY": "e2e-real-secret",
            "SEED_DEMO_DATA": True,
            "AUTH_RATE_LIMIT": 100,
        }
    )
    server = make_server("127.0.0.1", 0, flask_app, threaded=True)
    base_url = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        api = ApiClient(base_url=base_url)
        win = MainWindow(api_client=api)

        # 1. Register new player through UI
        win.register_tab_btn.click()
        win.register_name_input.setText("E2E Gamer")
        win.register_email_input.setText("e2e@example.com")
        win.register_password_input.setText("initialpass123")
        win.register_submit_btn.click()
        assert win.root_stack.currentWidget() is win.shell_page
        initial_token = api.token
        assert initial_token

        # 2. Sort Store price descending -> Among Us (1,390,000) first
        win.store_sort_combo.setCurrentIndex(win.store_sort_combo.findData("price_desc"))
        assert win.store_grid_layout.itemAt(0).widget().game.id == 5

        # 3. Save game 5 to wishlist, then move to cart
        win.open_game_detail(5)
        win.detail_wishlist_btn.click()
        win.nav_wishlist_btn.click()
        assert win.wishlist_items_layout.count() == 1
        win.wishlist_items_layout.itemAt(0).widget().move_btn.click()
        assert win.cart_badge_label.text() == "1"

        # 4. Add second game (3) directly to cart
        win.open_game_detail(3)
        win.detail_primary_btn.click()
        assert win.cart_badge_label.text() == "2"

        # 5. Apply WELCOME10 coupon (10% off 2,380,000 = 238,000 -> 2,142,000)
        win.nav_cart_btn.click()
        win.coupon_input.setText("WELCOME10")
        win.apply_coupon_btn.click()
        assert "2,142,000 VND" in win.cart_total_label.text()

        # 6. Complete atomic checkout
        win.checkout_btn.click()
        assert win.cart_items_layout.count() == 0
        assert "WELCOME10" in win.cart_banner_label.text()

        # 7. Verify both games appear in Library
        win.nav_library_btn.click()
        owned = [
            win.library_grid_layout.itemAt(i).widget().game.id
            for i in range(win.library_grid_layout.count())
        ]
        assert owned == [3, 5]

        # 8. Submit 5-star review on game 5 and verify persistence via API
        win.open_game_detail(5)
        win.review_comment_input.setText("Super fun with friends!")
        win.review_submit_btn.click()
        revs, avg, count = api.get_reviews(5)
        assert count == 1 and avg == 5.0 and revs[0].comment == "Super fun with friends!"

        # 9. Verify order history and Markdown receipt endpoint
        win.nav_orders_btn.click()
        assert win.orders_items_layout.count() == 2
        tx_id = api.get_transactions()[0].id
        receipt_md = api.get_receipt_markdown(tx_id)
        assert "WELCOME10" in receipt_md

        # 10. Rotate password via Profile -> old token immediately returns 401, new works
        win.nav_profile_btn.click()
        win.profile_password_input.setText("rotatedpass456")
        win.profile_save_btn.click()
        rotated_token = api.token
        assert rotated_token and rotated_token != initial_token

        r_old = requests.get(
            f"{base_url}/api/auth/me",
            headers={"Authorization": f"Bearer {initial_token}"},
            timeout=5,
        )
        assert r_old.status_code == 401
        r_new = requests.get(
            f"{base_url}/api/auth/me",
            headers={"Authorization": f"Bearer {rotated_token}"},
            timeout=5,
        )
        assert r_new.status_code == 200

        # 11. Logout via UI -> rotated token revoked server-side (401)
        win.logout_btn.click()
        assert win.root_stack.currentWidget() is win.auth_page
        r_revoked = requests.get(
            f"{base_url}/api/auth/me",
            headers={"Authorization": f"Bearer {rotated_token}"},
            timeout=5,
        )
        assert r_revoked.status_code == 401
        win.close()
    finally:
        server.shutdown()
        flask_app.extensions["db"].close()
