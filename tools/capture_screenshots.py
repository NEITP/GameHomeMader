"""Capture offscreen PySide6 desktop screenshots against an isolated temporary Flask server."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from client.api_client import ApiClient  # noqa: E402
from client.ui.main_window import DEMO_EMAIL, DEMO_PASSWORD, MainWindow  # noqa: E402
from server.app import create_app  # noqa: E402


def _grab(win: MainWindow, out_dir: Path, name: str) -> None:
    QApplication.processEvents()
    win.grab().save(str(out_dir / name), "PNG")


def capture(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    app_qt = QApplication.instance() or QApplication([])

    # Ensure readable fonts when rendered with Qt offscreen plugin on Windows
    from PySide6.QtGui import QFontDatabase

    win_fonts = Path("C:/Windows/Fonts")
    if win_fonts.is_dir():
        for ttf in ("segoeui.ttf", "segoeuib.ttf", "seguisym.ttf", "arial.ttf", "arialbd.ttf"):
            font_path = win_fonts / ttf
            if font_path.is_file():
                QFontDatabase.addApplicationFont(str(font_path))

    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "shots.db"
        flask_app = create_app(
            {
                "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
                "SECRET_KEY": "screenshot-secret",
                "SEED_DEMO_DATA": True,
                "AUTH_RATE_LIMIT": 1000,
            }
        )
        server = make_server("127.0.0.1", 0, flask_app, threaded=True)
        port = server.server_port
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            api = ApiClient(base_url=f"http://127.0.0.1:{port}")
            win = MainWindow(api_client=api)
            win.resize(1280, 800)
            win.show()
            _grab(win, out_dir, "login.png")

            # Sign in as demo user (owns GTA 5)
            win.login_email_input.setText(DEMO_EMAIL)
            win.login_password_input.setText(DEMO_PASSWORD)
            win._handle_login()
            app_qt.processEvents()

            # Pre-populate wishlist (Elden Ring) & cart (Cyberpunk 2077 + God of War Ragnarok)
            api.add_to_wishlist(4)
            api.add_to_cart(2)
            api.add_to_cart(3)
            win.refresh_all_data()
            win.show_section("store", refresh=True)
            _grab(win, out_dir, "store.png")

            # Game detail with reviews
            win.open_game_detail(1)
            _grab(win, out_dir, "detail.png")

            # Wishlist
            win.show_section("wishlist", refresh=True)
            _grab(win, out_dir, "wishlist.png")

            # Cart with applied WELCOME10 coupon
            win.show_section("cart", refresh=True)
            win.coupon_input.setText("WELCOME10")
            win.handle_apply_coupon()
            _grab(win, out_dir, "cart.png")

            # Library
            win.show_section("library", refresh=True)
            _grab(win, out_dir, "library.png")

            # Orders history
            win.show_section("orders", refresh=True)
            _grab(win, out_dir, "orders.png")

            # Profile with spending analytics
            win.show_section("profile", refresh=True)
            _grab(win, out_dir, "profile.png")

            win.close()
        finally:
            server.shutdown()
            flask_app.extensions["db"].close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="docs/screenshots")
    args = parser.parse_args()
    capture(Path(args.out))
    print(f"Captured screenshots to {args.out}")


if __name__ == "__main__":
    main()
