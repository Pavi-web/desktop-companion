"""Pastel design system (lavender, pink, cream, muted blue) for MayaKannan."""

from __future__ import annotations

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
    return f"""
    QWidget {{
        font-family: "Segoe UI", "Inter", sans-serif;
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

    QLineEdit:focus, QTimeEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {p["lavender_deep"]};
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
    """
