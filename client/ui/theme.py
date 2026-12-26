"""Dark-mode palette, asset directory, and QSS stylesheet for Games Traders."""

from __future__ import annotations

from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"
CHEVRON_DOWN_URL = (ASSETS_DIR / "icons" / "chevron-down.svg").as_posix()

BG_CANVAS = "#1f232a"
BG_SIDEBAR = "#16191d"
BG_CARD = "#252a34"
BG_INPUT = "#1a1e24"
BG_HOVER = "#2d3340"
BORDER_SUBTLE = "#323947"
BORDER_STRONG = "#414a5c"
ACCENT = "#EC8482"
ACCENT_HOVER = "#f29b99"
ACCENT_PRESSED = "#d86e6c"
ACCENT_SOFT = "rgba(236, 132, 130, 0.16)"
SUCCESS = "#34D399"
SUCCESS_SOFT = "rgba(52, 211, 153, 0.16)"
WARNING = "#FBBF24"
WARNING_SOFT = "rgba(251, 191, 36, 0.16)"
TEXT_PRIMARY = "#F3F4F6"
TEXT_SECONDARY = "#A3AAB8"
TEXT_MUTED = "#737B8C"

DARK_THEME_QSS = f"""
QWidget {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", "Inter", "Noto Sans", "Arial", sans-serif;
    font-size: 13px;
}}

QMainWindow, QWidget#CentralRoot, QWidget#AuthPage, QWidget#ContentArea {{
    background-color: {BG_CANVAS};
}}

QFrame#Sidebar {{
    background-color: {BG_SIDEBAR};
    border-right: 1px solid {BORDER_SUBTLE};
}}

QFrame#AuthCard {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 16px;
}}

QFrame#AuthHero {{
    background-color: {BG_SIDEBAR};
    border-top-left-radius: 15px;
    border-bottom-left-radius: 15px;
    border-right: 1px solid {BORDER_SUBTLE};
}}

QFrame#Card, QFrame#SummaryPanel, QFrame#ProfileCard, QFrame#DetailPanel, QFrame#HeroBanner {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 12px;
}}

QFrame#HeroBanner {{
    border: 1px solid rgba(236, 132, 130, 0.35);
}}

QFrame#UserPill {{
    background-color: #1e2229;
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
}}

QFrame#DemoHintBox {{
    background-color: #1d2128;
    border: 1px dashed {BORDER_STRONG};
    border-radius: 8px;
}}

QFrame#GameCard {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 12px;
}}

QFrame#GameCard:hover {{
    background-color: #292f3b;
    border: 1px solid {ACCENT};
}}

QFrame#CartItemRow {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 12px;
}}

QFrame#CartItemRow:hover {{
    border: 1px solid {BORDER_STRONG};
}}

QFrame#EmptyState {{
    background-color: #222630;
    border: 1px dashed {BORDER_STRONG};
    border-radius: 12px;
}}

QFrame#StatBox {{
    background-color: #1d2128;
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
}}

QFrame#Divider {{
    background-color: {BORDER_SUBTLE};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QLabel#BrandTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
    letter-spacing: 0.3px;
}}

QLabel#BrandSubtitle {{
    font-size: 10px;
    font-weight: 600;
    color: {ACCENT};
    letter-spacing: 1.4px;
}}

QLabel#HeroHeading {{
    font-size: 28px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#PageTitle {{
    font-size: 24px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#SectionTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#DetailTitle {{
    font-size: 26px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#Subtitle, QLabel#MutedLabel {{
    color: {TEXT_SECONDARY};
    font-size: 13px;
}}

QLabel#Caption {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

QLabel#FieldLabel {{
    color: {TEXT_SECONDARY};
    font-size: 12px;
    font-weight: 600;
}}

QLabel#CardTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#CardPrice {{
    font-size: 14px;
    font-weight: 700;
    color: {ACCENT};
}}

QLabel#TotalPrice {{
    font-size: 22px;
    font-weight: 700;
    color: {ACCENT};
}}

QLabel#DetailPrice {{
    font-size: 22px;
    font-weight: 700;
    color: {ACCENT};
}}

QLabel#StatValue {{
    font-size: 20px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#GenrePill {{
    background-color: #1c2027;
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 9px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#StatusOwned {{
    background-color: rgba(17, 24, 39, 0.92);
    color: {SUCCESS};
    border: 1px solid {SUCCESS};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}

QLabel#StatusInCart {{
    background-color: rgba(17, 24, 39, 0.92);
    color: {ACCENT};
    border: 1px solid {ACCENT};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}

QLabel#StatusAvailable {{
    background-color: rgba(17, 24, 39, 0.85);
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_STRONG};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}

QLabel#NavBadge {{
    background-color: {ACCENT};
    color: #16191d;
    border-radius: 9px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#BannerError {{
    background-color: rgba(239, 68, 68, 0.16);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.55);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#BannerSuccess {{
    background-color: rgba(52, 211, 153, 0.14);
    color: #6EE7B7;
    border: 1px solid rgba(52, 211, 153, 0.5);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#BannerInfo {{
    background-color: rgba(236, 132, 130, 0.14);
    color: #F7B4B2;
    border: 1px solid rgba(236, 132, 130, 0.45);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLineEdit, QComboBox {{
    background-color: {BG_INPUT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: {ACCENT};
    selection-color: #16191d;
}}

QLineEdit:focus, QComboBox:focus {{
    border: 1px solid {ACCENT};
}}

QLineEdit:hover, QComboBox:hover {{
    border: 1px solid {BORDER_STRONG};
}}

QComboBox::drop-down {{
    border: none;
    width: 26px;
}}

QComboBox::down-arrow {{
    image: url("{CHEVRON_DOWN_URL}");
    width: 14px;
    height: 14px;
    margin-right: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    selection-background-color: {ACCENT};
    selection-color: #16191d;
    padding: 4px;
    outline: none;
}}

QPushButton {{
    background-color: {BG_HOVER};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13px;
}}

QPushButton:hover {{
    background-color: #363e4e;
    border-color: {BORDER_STRONG};
}}

QPushButton:pressed {{
    background-color: #252a34;
}}

QPushButton:disabled {{
    background-color: #20242c;
    color: {TEXT_MUTED};
    border-color: #2a303c;
}}

QPushButton#PrimaryButton {{
    background-color: {ACCENT};
    color: #16191d;
    border: 1px solid {ACCENT};
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {ACCENT_PRESSED};
    border-color: {ACCENT_PRESSED};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: #4b3a3b;
    color: #8f7e7f;
    border-color: #4b3a3b;
}}

QPushButton#DangerGhostButton {{
    background-color: transparent;
    color: #F87171;
    border: 1px solid rgba(248, 113, 113, 0.45);
    padding: 6px 12px;
    font-size: 12px;
}}

QPushButton#DangerGhostButton:hover {{
    background-color: rgba(248, 113, 113, 0.14);
    border-color: #F87171;
}}

QPushButton#GhostButton {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_SUBTLE};
    padding: 6px 12px;
    font-size: 12px;
}}

QPushButton#GhostButton:hover {{
    background-color: {BG_HOVER};
    color: {TEXT_PRIMARY};
    border-color: {BORDER_STRONG};
}}

QPushButton#NavButton {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: none;
    border-left: 3px solid transparent;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: #1f242c;
    color: {TEXT_PRIMARY};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {ACCENT_SOFT};
    color: {TEXT_PRIMARY};
    border-left: 3px solid {ACCENT};
}}

QPushButton#TabButton {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: none;
    border-bottom: 2px solid {BORDER_SUBTLE};
    border-radius: 0px;
    padding: 10px 18px;
    font-size: 14px;
    font-weight: 600;
}}

QPushButton#TabButton:hover {{
    color: {TEXT_PRIMARY};
}}

QPushButton#TabButton[active="true"] {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
}}

QPushButton#LogoutButton {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 9px 14px;
    text-align: left;
    font-weight: 600;
}}

QPushButton#LogoutButton:hover {{
    background-color: rgba(236, 132, 130, 0.14);
    color: {ACCENT};
    border-color: rgba(236, 132, 130, 0.45);
}}

QCheckBox {{
    color: {TEXT_SECONDARY};
    spacing: 8px;
    font-size: 13px;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {BORDER_STRONG};
    background-color: {BG_INPUT};
}}

QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QWidget#ScrollContent {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background-color: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background-color: #363d4b;
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: #4b5568;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}

QScrollBar:horizontal {{
    height: 0px;
}}
"""

LIGHT_THEME_QSS = f"""
QWidget {{
    background-color: transparent;
    color: #1e2430;
    font-family: "Segoe UI", "Inter", "Noto Sans", "Arial", sans-serif;
    font-size: 13px;
}}

QMainWindow, QWidget#CentralRoot, QWidget#AuthPage, QWidget#ContentArea {{
    background-color: #f3f5f8;
}}

QFrame#Sidebar {{
    background-color: #ffffff;
    border-right: 1px solid #d9e0ea;
}}

QFrame#AuthCard, QFrame#Card, QFrame#SummaryPanel, QFrame#ProfileCard,
QFrame#DetailPanel, QFrame#HeroBanner, QFrame#GameCard, QFrame#CartItemRow {{
    background-color: #ffffff;
    border: 1px solid #d9e0ea;
    border-radius: 12px;
}}

QFrame#GameCard:hover {{
    background-color: #fff7f7;
    border: 1px solid #d86e6c;
}}

QFrame#AuthHero, QFrame#UserPill, QFrame#StatBox, QFrame#DemoHintBox, QFrame#EmptyState {{
    background-color: #edf1f7;
    border: 1px solid #d9e0ea;
    border-radius: 10px;
}}

QFrame#Divider {{
    background-color: #d9e0ea;
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QLabel#BrandTitle, QLabel#HeroHeading, QLabel#PageTitle, QLabel#SectionTitle,
QLabel#DetailTitle, QLabel#CardTitle, QLabel#StatValue {{
    color: #171c26;
}}

QLabel#Subtitle, QLabel#MutedLabel, QLabel#FieldLabel {{
    color: #4b5565;
}}

QLabel#Caption {{
    color: #697586;
}}

QLabel#BrandSubtitle, QLabel#CardPrice, QLabel#TotalPrice, QLabel#DetailPrice {{
    color: #c95654;
}}

QLabel#GenrePill {{
    background-color: #eef2f6;
    color: #364152;
    border: 1px solid #d0d7e2;
    border-radius: 9px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#StatusOwned {{
    background-color: rgba(255, 255, 255, 0.94);
    color: #059669;
    border: 1px solid #059669;
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}}

QLabel#StatusInCart {{
    background-color: rgba(255, 255, 255, 0.94);
    color: #c95654;
    border: 1px solid #c95654;
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}}

QLabel#StatusAvailable {{
    background-color: rgba(255, 255, 255, 0.92);
    color: #4b5565;
    border: 1px solid #9aa4b2;
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}}

QLabel#NavBadge {{
    background-color: #d86e6c;
    color: #ffffff;
    border-radius: 9px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#BannerError {{
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #fca5a5;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#BannerSuccess {{
    background-color: #d1fae5;
    color: #065f46;
    border: 1px solid #6ee7b7;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#BannerInfo {{
    background-color: #ffe4e6;
    color: #9f1239;
    border: 1px solid #fda4af;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QLineEdit, QComboBox {{
    background-color: #ffffff;
    color: #171c26;
    border: 1px solid #c9d2df;
    border-radius: 8px;
    padding: 8px 12px;
}}

QLineEdit:focus, QComboBox:focus {{
    border: 1px solid #d86e6c;
}}

QComboBox::drop-down {{
    border: none;
    width: 26px;
}}

QComboBox::down-arrow {{
    image: url("{CHEVRON_DOWN_URL}");
    width: 14px;
    height: 14px;
    margin-right: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: #ffffff;
    color: #171c26;
    border: 1px solid #c9d2df;
    selection-background-color: #d86e6c;
    selection-color: #ffffff;
}}

QPushButton {{
    background-color: #eef2f6;
    color: #171c26;
    border: 1px solid #c9d2df;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: #e3e8ef;
}}

QPushButton#PrimaryButton {{
    background-color: #d86e6c;
    color: #ffffff;
    border: 1px solid #d86e6c;
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: #c95654;
}}

QPushButton#DangerGhostButton {{
    background-color: transparent;
    color: #dc2626;
    border: 1px solid rgba(220, 38, 38, 0.45);
    padding: 6px 12px;
    font-size: 12px;
}}

QPushButton#GhostButton, QPushButton#LogoutButton {{
    background-color: transparent;
    color: #364152;
    border: 1px solid #c9d2df;
    padding: 6px 12px;
    font-size: 12px;
}}

QPushButton#NavButton {{
    background-color: transparent;
    color: #4b5565;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: #f3f5f8;
    color: #171c26;
}}

QPushButton#NavButton[active="true"] {{
    background-color: rgba(216, 110, 108, 0.14);
    color: #171c26;
    border-left: 3px solid #d86e6c;
}}

QScrollArea, QWidget#ScrollContent {{
    border: none;
    background-color: transparent;
}}
"""
