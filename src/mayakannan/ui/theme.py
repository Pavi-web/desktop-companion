"""Pastel design system (lavender, pink, cream, muted blue) for MayaKannan."""

from __future__ import annotations

from pathlib import Path

_ICONS_DIR = Path(__file__).resolve().parents[3] / "assets" / "icons"


def _icon_url(name: str) -> str:
    return (_ICONS_DIR / name).resolve().as_posix()

PALETTE = {
    "cream_bg": "#FFF9F5",
    "surface": "#FFFFFF",
    "surface_soft": "#FCF6FA",
    "lavender": "#C9B8E8",
    "lavender_soft": "#EFE8FA",
    "lavender_deep": "#7A5CB8",
    "pink": "#F4C2D7",
    "pink_soft": "#FCEAF1",
    "pink_deep": "#C26D95",
    "blue": "#B5CDE4",
    "blue_soft": "#E9F1F9",
    "blue_deep": "#517CA6",
    "border": "#E6DFF0",
    "text": "#3B3346",
    "text_muted": "#726780",
    "success_bg": "#E7F4EE",
    "success_fg": "#3E7A62",
    "warn_bg": "#FDF0E4",
    "warn_fg": "#9A6234",
}


def build_stylesheet() -> str:
    """Return the unified Qt stylesheet for MayaKannan windows and dialogs."""
    p = PALETTE
    check_url = _icon_url("check_white.png")
    up_url = _icon_url("chevron_up.png")
    down_url = _icon_url("chevron_down.png")
    return f"""
    QWidget {{
        font-family: "Segoe UI", "Nirmala UI", "Kartika", "Inter", sans-serif;
        font-size: 13px;
        color: {p["text"]};
    }}

    QMainWindow, QDialog {{
        background-color: {p["cream_bg"]};
    }}

    QFrame#HeroCard {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {p["lavender_soft"]},
            stop: 0.55 {p["pink_soft"]},
            stop: 1 {p["blue_soft"]}
        );
        border: 1px solid {p["border"]};
        border-radius: 20px;
    }}

    QFrame#PastelCard {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 16px;
    }}

    QFrame#SoftBanner {{
        background-color: {p["blue_soft"]};
        border: 1px solid {p["blue"]};
        border-radius: 12px;
    }}

    QLabel#TitleLabel {{
        font-size: 24px;
        font-weight: 700;
        color: {p["text"]};
        background: transparent;
    }}

    QLabel#SubtitleLabel {{
        font-size: 13px;
        color: {p["text_muted"]};
        background: transparent;
    }}

    QLabel#SectionTitle {{
        font-size: 14px;
        font-weight: 600;
        color: {p["lavender_deep"]};
        background: transparent;
    }}

    QLabel#CardValue {{
        font-size: 16px;
        font-weight: 600;
        color: {p["text"]};
        background: transparent;
    }}

    QLabel#MutedLabel {{
        font-size: 12px;
        color: {p["text_muted"]};
        background: transparent;
    }}

    QLabel#StatusPillOnline {{
        background-color: {p["success_bg"]};
        color: {p["success_fg"]};
        border: 1px solid #C8E5D8;
        border-radius: 11px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#StatusPillOffline {{
        background-color: {p["warn_bg"]};
        color: {p["warn_fg"]};
        border: 1px solid #F0D5BC;
        border-radius: 11px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#StatusPillLavender {{
        background-color: {p["lavender_soft"]};
        color: {p["lavender_deep"]};
        border: 1px solid {p["lavender"]};
        border-radius: 11px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 8px 16px;
        font-weight: 600;
        color: {p["text"]};
    }}

    QPushButton:hover {{
        background-color: {p["lavender_soft"]};
        border-color: {p["lavender"]};
    }}

    QPushButton:pressed {{
        background-color: {p["pink_soft"]};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p["lavender_deep"]};
        border: 1px solid {p["lavender_deep"]};
        color: #FFFFFF;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: #6B4DA8;
    }}

    QPushButton#SecondaryPinkButton {{
        background-color: {p["pink_soft"]};
        border: 1px solid {p["pink"]};
        color: {p["pink_deep"]};
    }}

    QPushButton#SecondaryPinkButton:hover {{
        background-color: {p["pink"]};
        color: {p["text"]};
    }}

    QLineEdit, QTimeEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 9px;
        padding: 6px 10px;
        color: {p["text"]};
    }}

    QTimeEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        padding-right: 26px;
    }}

    QLineEdit:focus, QTimeEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {p["lavender_deep"]};
    }}

    QTimeEdit::up-button, QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 22px;
        border: none;
        border-left: 1px solid {p["border"]};
        border-top-right-radius: 8px;
        background-color: {p["lavender_soft"]};
    }}

    QTimeEdit::down-button, QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 22px;
        border: none;
        border-left: 1px solid {p["border"]};
        border-top: 1px solid {p["border"]};
        border-bottom-right-radius: 8px;
        background-color: {p["lavender_soft"]};
    }}

    QTimeEdit::up-button:hover, QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QTimeEdit::down-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {p["lavender"]};
    }}

    QTimeEdit::up-arrow, QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url("{up_url}");
        width: 10px;
        height: 10px;
    }}

    QTimeEdit::down-arrow, QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url("{down_url}");
        width: 10px;
        height: 10px;
    }}

    QComboBox::drop-down {{
        subcontrol-origin: border;
        subcontrol-position: center right;
        width: 26px;
        border: none;
        border-left: 1px solid {p["border"]};
        border-top-right-radius: 8px;
        border-bottom-right-radius: 8px;
        background-color: {p["lavender_soft"]};
    }}

    QComboBox::drop-down:hover {{
        background-color: {p["lavender"]};
    }}

    QComboBox::down-arrow {{
        image: url("{down_url}");
        width: 11px;
        height: 11px;
    }}

    QCheckBox {{
        spacing: 8px;
        color: {p["text"]};
    }}

    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 1px solid {p["lavender"]};
        background-color: {p["surface"]};
    }}

    QCheckBox::indicator:checked {{
        background-color: {p["lavender_deep"]};
        border-color: {p["lavender_deep"]};
        image: url("{check_url}");
    }}

    QSpinBox:disabled, QDoubleSpinBox:disabled, QTimeEdit:disabled {{
        background-color: {p["surface_soft"]};
        color: {p["text_muted"]};
    }}

    QGroupBox {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 14px;
        margin-top: 10px;
        padding: 14px 12px 12px 12px;
        font-weight: 600;
        color: {p["lavender_deep"]};
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 14px;
        padding: 0 6px;
        background-color: {p["cream_bg"]};
    }}

    QMenu {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 6px;
    }}

    QMenu::item {{
        padding: 7px 18px;
        border-radius: 6px;
    }}

    QMenu::item:selected {{
        background-color: {p["lavender_soft"]};
        color: {p["lavender_deep"]};
    }}

    QMenu::separator {{
        height: 1px;
        background-color: {p["border"]};
        margin: 4px 8px;
    }}

    QToolTip {{
        background-color: {p["text"]};
        color: {p["cream_bg"]};
        border: none;
        border-radius: 6px;
        padding: 5px 9px;
    }}

    QFrame#ConversationBubbleCard {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {p["cream_bg"]},
            stop: 0.6 {p["surface"]},
            stop: 1 {p["lavender_soft"]}
        );
        border: 1.5px solid {p["lavender"]};
        border-radius: 18px;
    }}

    QLabel#BubbleText {{
        font-family: "Segoe UI", "Nirmala UI", "Kartika", sans-serif;
        font-size: 13px;
        line-height: 1.35;
        color: {p["text"]};
        background: transparent;
    }}

    QLabel#BubbleHeader {{
        font-size: 11px;
        font-weight: 700;
        color: {p["lavender_deep"]};
        background: transparent;
    }}

    QPushButton#BubbleCloseButton {{
        background: transparent;
        border: none;
        border-radius: 9px;
        padding: 2px 6px;
        color: {p["text_muted"]};
        font-weight: 700;
    }}

    QPushButton#BubbleCloseButton:hover {{
        background-color: {p["pink_soft"]};
        color: {p["pink_deep"]};
    }}

    QPushButton#BubbleOptionButton {{
        background-color: {p["pink_soft"]};
        border: 1px solid {p["pink"]};
        border-radius: 10px;
        padding: 5px 10px;
        font-size: 12px;
        font-weight: 600;
        color: {p["text"]};
    }}

    QPushButton#BubbleOptionButton:hover {{
        background-color: {p["lavender_soft"]};
        border-color: {p["lavender"]};
        color: {p["lavender_deep"]};
    }}

    QTabWidget::pane {{
        border: 1px solid {p["border"]};
        border-radius: 12px;
        background-color: {p["cream_bg"]};
        top: -1px;
    }}

    QTabBar::tab {{
        background-color: {p["surface"]};
        border: 1px solid {p["border"]};
        border-bottom: none;
        border-top-left-radius: 9px;
        border-top-right-radius: 9px;
        padding: 7px 14px;
        margin-right: 4px;
        color: {p["text_muted"]};
        font-weight: 600;
    }}

    QTabBar::tab:selected {{
        background-color: {p["lavender_soft"]};
        color: {p["lavender_deep"]};
    }}

    QSlider::groove:horizontal {{
        height: 6px;
        border-radius: 3px;
        background: {p["border"]};
    }}

    QSlider::sub-page:horizontal {{
        height: 6px;
        border-radius: 3px;
        background: {p["lavender_deep"]};
    }}

    QSlider::handle:horizontal {{
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
        background: {p["lavender_deep"]};
        border: 2px solid #FFFFFF;
    }}
    """
