"""Modern minimalist Windows 11 QSS stylesheet generator for NoviVoca."""

from __future__ import annotations

from novivoca.config.paths import get_assets_dir
from novivoca.theme.palette import ThemePalette


def build_stylesheet(p: ThemePalette) -> str:
    """Generate the complete application QSS stylesheet from a ThemePalette."""
    icons_dir = get_assets_dir() / "icons"
    chevron_path = (
        icons_dir / ("chevron_down_dark.svg" if p.is_dark else "chevron_down_light.svg")
    ).as_posix()
    check_path = (icons_dir / "checkmark_white.svg").as_posix()
    return f"""
    /* === Global Reset & Base Typography === */
    QWidget {{
        font-family: "Segoe UI", "Segoe UI Variable", "Noto Sans", sans-serif;
        font-size: 13px;
        color: {p.text_primary};
        background-color: transparent;
    }}

    QMainWindow, QDialog {{
        background-color: {p.bg_base};
        color: {p.text_primary};
    }}

    QWidget#CentralRoot, QWidget#ContentHost, QWidget#PageContainer, QScrollArea > QWidget > QWidget {{
        background-color: {p.bg_base};
    }}

    /* === Sidebar Navigation === */
    QFrame#Sidebar {{
        background-color: {p.bg_sidebar};
        border-right: 1px solid {p.border};
    }}

    QLabel#SidebarBrandName {{
        font-size: 17px;
        font-weight: 700;
        color: {p.text_primary};
        letter-spacing: -0.3px;
    }}

    QLabel#SidebarSlogan {{
        font-size: 10px;
        color: {p.text_secondary};
    }}

    QLabel#SidebarVersion {{
        font-size: 11px;
        color: {p.text_muted};
        padding: 4px 12px;
    }}

    QPushButton[role="nav"] {{
        text-align: left;
        padding: 10px 14px;
        border: 1px solid transparent;
        border-radius: 8px;
        font-size: 13.5px;
        font-weight: 500;
        color: {p.text_secondary};
        background-color: transparent;
    }}

    QPushButton[role="nav"]:hover {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
    }}

    QPushButton[role="nav"][active="true"] {{
        background-color: {p.accent_soft};
        color: {p.accent_light if p.is_dark else p.accent};
        font-weight: 600;
        border: 1px solid {p.border if p.is_dark else "#DBEAFE"};
    }}

    /* === Typography Roles === */
    QLabel[role="page_title"] {{
        font-size: 24px;
        font-weight: 700;
        color: {p.text_primary};
        letter-spacing: -0.4px;
    }}

    QLabel[role="page_subtitle"] {{
        font-size: 13px;
        color: {p.text_secondary};
    }}

    QLabel[role="section_title"] {{
        font-size: 15px;
        font-weight: 600;
        color: {p.text_primary};
    }}

    QLabel[role="muted"] {{
        font-size: 12px;
        color: {p.text_secondary};
    }}

    QLabel[role="kpi_value"] {{
        font-size: 26px;
        font-weight: 700;
        color: {p.text_primary};
        letter-spacing: -0.5px;
    }}

    QLabel[role="kpi_label"] {{
        font-size: 12px;
        font-weight: 500;
        color: {p.text_secondary};
    }}

    QLabel[role="prompt_word"] {{
        font-size: 32px;
        font-weight: 700;
        color: {p.text_primary};
    }}

    /* === Cards & Panels === */
    QFrame[role="card"] {{
        background-color: {p.bg_card};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}

    QFrame[role="card_subtle"] {{
        background-color: {p.bg_surface_alt};
        border: 1px solid {p.border};
        border-radius: 10px;
    }}

    QFrame[role="drop_zone"] {{
        background-color: {p.bg_surface_alt};
        border: 2px dashed {p.border_strong};
        border-radius: 12px;
    }}

    QFrame[role="drop_zone"][dragActive="true"] {{
        background-color: {p.accent_soft};
        border: 2px dashed {p.accent};
    }}

    /* === Semantic Banners === */
    QFrame[role="banner_success"] {{
        background-color: {p.success_soft};
        border: 1px solid {p.success_border};
        border-radius: 10px;
    }}

    QFrame[role="banner_danger"] {{
        background-color: {p.danger_soft};
        border: 1px solid {p.danger_border};
        border-radius: 10px;
    }}

    QFrame[role="banner_warning"] {{
        background-color: {p.warning_soft};
        border: 1px solid {p.warning_border};
        border-radius: 10px;
    }}

    QFrame[role="banner_info"] {{
        background-color: {p.accent_soft};
        border: 1px solid {p.border_strong};
        border-radius: 10px;
    }}

    /* === Badges === */
    QLabel[role="badge"] {{
        padding: 3px 10px;
        border-radius: 11px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    QLabel[badge="not_started"] {{
        background-color: {p.bg_hover};
        color: {p.text_secondary};
        border: 1px solid {p.border};
    }}

    QLabel[badge="learning_in_progress"] {{
        background-color: {p.accent_soft};
        color: {p.accent_light if p.is_dark else p.accent};
        border: 1px solid {p.border_strong if p.is_dark else "#BFDBFE"};
    }}

    QLabel[badge="exam_in_progress"] {{
        background-color: {p.warning_soft};
        color: {p.warning};
        border: 1px solid {p.warning_border};
    }}

    QLabel[badge="passed"] {{
        background-color: {p.success_soft};
        color: {p.success};
        border: 1px solid {p.success_border};
    }}

    QLabel[badge="draft"] {{
        background-color: {p.warning_soft};
        color: {p.warning};
        border: 1px solid {p.warning_border};
    }}

    /* === Buttons === */
    QPushButton {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border_strong};
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
        min-height: 20px;
    }}

    QPushButton:hover {{
        background-color: {p.bg_hover};
        border-color: {p.border_strong};
    }}

    QPushButton:pressed {{
        background-color: {p.bg_selected};
    }}

    QPushButton:disabled {{
        color: {p.text_muted};
        background-color: {p.bg_surface_alt};
        border-color: {p.border};
    }}

    QPushButton[role="primary"] {{
        background-color: {p.accent};
        color: {p.text_on_accent};
        border: 1px solid {p.accent};
        font-weight: 600;
    }}

    QPushButton[role="primary"]:hover {{
        background-color: {p.accent_hover};
        border-color: {p.accent_hover};
    }}

    QPushButton[role="primary"]:pressed {{
        background-color: {p.accent_pressed};
    }}

    QPushButton[role="primary"]:disabled {{
        background-color: {p.border};
        color: {p.text_muted};
        border-color: {p.border};
    }}

    QPushButton[role="success"] {{
        background-color: {p.success};
        color: #FFFFFF;
        border: 1px solid {p.success};
        font-weight: 600;
    }}

    QPushButton[role="success"]:hover {{
        background-color: #15803D;
    }}

    QPushButton[role="danger"] {{
        background-color: transparent;
        color: {p.danger};
        border: 1px solid {p.danger_border};
    }}

    QPushButton[role="danger"]:hover {{
        background-color: {p.danger_soft};
        border-color: {p.danger};
    }}

    QPushButton[role="danger_solid"] {{
        background-color: {p.danger};
        color: #FFFFFF;
        border: 1px solid {p.danger};
        font-weight: 600;
    }}

    QPushButton[role="danger_solid"]:hover {{
        background-color: #B91C1C;
    }}

    QPushButton[role="ghost"] {{
        background-color: transparent;
        border: 1px solid transparent;
        color: {p.text_secondary};
        padding: 6px 10px;
    }}

    QPushButton[role="ghost"]:hover {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
    }}

    QPushButton[role="segmented"] {{
        background-color: {p.bg_surface_alt};
        color: {p.text_secondary};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
    }}

    QPushButton[role="segmented"][active="true"] {{
        background-color: {p.accent};
        color: #FFFFFF;
        border-color: {p.accent};
        font-weight: 600;
    }}

    /* === Inputs & Selectors === */
    QLineEdit, QComboBox, QDateEdit, QSpinBox {{
        background-color: {p.bg_input};
        color: {p.text_primary};
        border: 1px solid {p.border_strong};
        border-radius: 8px;
        padding: 7px 12px;
        min-height: 22px;
        selection-background-color: {p.accent};
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{
        border: 2px solid {p.accent};
        padding: 6px 11px;
    }}

    QLineEdit[role="answer_input"] {{
        font-size: 16px;
        padding: 12px 16px;
        border-radius: 10px;
        min-height: 26px;
    }}

    QLineEdit[role="answer_input"]:focus {{
        padding: 11px 15px;
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: none;
    }}

    QComboBox::down-arrow {{
        image: url("{chevron_path}");
        width: 12px;
        height: 12px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border_strong};
        selection-background-color: {p.accent_soft};
        selection-color: {p.accent_light if p.is_dark else p.accent};
        outline: 0;
        padding: 4px;
    }}

    /* === Tables === */
    QTableWidget, QTableView {{
        background-color: {p.bg_card};
        alternate-background-color: {p.bg_surface_alt};
        color: {p.text_primary};
        gridline-color: {p.border};
        border: 1px solid {p.border};
        border-radius: 10px;
        selection-background-color: {p.accent_soft};
        selection-color: {p.text_primary};
        outline: 0;
    }}

    QTableWidget::item, QTableView::item {{
        padding: 6px 10px;
        border-bottom: 1px solid {p.border};
    }}

    QHeaderView::section {{
        background-color: {p.bg_surface_alt};
        color: {p.text_secondary};
        font-weight: 600;
        font-size: 12px;
        padding: 8px 10px;
        border: none;
        border-bottom: 1px solid {p.border};
        border-right: 1px solid {p.border};
    }}

    QHeaderView::section:last {{
        border-right: none;
    }}

    QTableCornerButton::section {{
        background-color: {p.bg_surface_alt};
        border: none;
    }}

    /* === Checkboxes & Radio === */
    QCheckBox {{
        spacing: 8px;
        color: {p.text_primary};
    }}

    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 1.5px solid {p.border_strong};
        background-color: {p.bg_input};
    }}

    QCheckBox::indicator:checked {{
        background-color: {p.accent};
        border-color: {p.accent};
        image: url("{check_path}");
    }}

    /* === Progress Bar === */
    QProgressBar {{
        background-color: {p.bg_hover};
        border: none;
        border-radius: 4px;
        min-height: 8px;
        max-height: 8px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {p.accent};
        border-radius: 4px;
    }}

    QProgressBar[variant="success"]::chunk {{
        background-color: {p.success};
    }}

    /* === Scroll Areas & Scrollbars === */
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {p.border_strong};
        min-height: 30px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {p.border_strong};
        min-width: 30px;
        border-radius: 4px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
        width: 0px;
    }}

    /* === Tooltips === */
    QToolTip {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border_strong};
        padding: 6px 10px;
        border-radius: 6px;
        font-size: 12px;
    }}

    /* === Separators === */
    QFrame[frameShape="4"], QFrame[frameShape="5"] {{
        color: {p.border};
        background-color: {p.border};
    }}
    """
