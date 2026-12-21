"""Entry point for the Games Traders PySide6 desktop client."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from client.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Games Traders")
    app.setOrganizationName("Games Traders")

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
