"""Simple bilingual help dialog explaining NoviVoca's 5+5 lesson passing rules."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from novivoca.i18n.manager import TranslationManager
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import StyledDialog
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap


def create_help_icon_button(parent: QWidget | None = None) -> QPushButton:
    """Create a minimalist circular '?' help button placed beside section headings."""
    btn = QPushButton(parent)
    btn.setProperty("role", "ghost")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFixedSize(30, 30)
    btn.setIconSize(icon_size(18))
    btn.setStyleSheet("padding: 0px; border-radius: 15px;")
    return btn


def style_help_icon_button(btn: QPushButton, i18n: TranslationManager, theme: ThemeManager) -> None:
    p = theme.palette
    btn.setIcon(make_icon("help_circle", p.text_secondary, 18))
    btn.setToolTip(i18n.t("help.passing_rules.tooltip"))


class PassingRulesDialog(StyledDialog):
    """Explains the two-stage 5+5 lesson passing system in plain, friendly language."""

    def __init__(
        self,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(theme_manager, parent)
        t = i18n.t
        p = theme_manager.palette

        self.setWindowTitle(t("help.passing_rules.title"))
        self.setMinimumWidth(540)
        self.setMaximumWidth(640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(10)
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(render_svg_pixmap("help_circle", p.accent_light if p.is_dark else p.accent, 24))
        title_lbl = QLabel(t("help.passing_rules.title"), self)
        title_lbl.setProperty("role", "section_title")
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700;")
        title_lbl.setWordWrap(True)
        top.addWidget(icon_lbl)
        top.addWidget(title_lbl, 1)
        layout.addLayout(top)

        intro_lbl = QLabel(t("help.passing_rules.intro"), self)
        intro_lbl.setProperty("role", "muted")
        intro_lbl.setWordWrap(True)
        layout.addWidget(intro_lbl)

        for title_key, body_key, role in (
            ("help.passing_rules.stage1_title", "help.passing_rules.stage1_body", "card_subtle"),
            ("help.passing_rules.stage2_title", "help.passing_rules.stage2_body", "card_subtle"),
            ("help.passing_rules.extra_title", "help.passing_rules.extra_body", "banner_info"),
        ):
            box = QFrame(self)
            box.setProperty("role", role)
            bl = QVBoxLayout(box)
            bl.setContentsMargins(16, 12, 16, 12)
            bl.setSpacing(6)

            st_lbl = QLabel(t(title_key), box)
            st_lbl.setStyleSheet("font-weight: 700; font-size: 13.5px;")
            body_lbl = QLabel(t(body_key), box)
            body_lbl.setWordWrap(True)
            body_lbl.setStyleSheet(f"color: {p.text_primary}; font-size: 12.5px; line-height: 1.4;")
            bl.addWidget(st_lbl)
            bl.addWidget(body_lbl)
            layout.addWidget(box)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        ok_btn = QPushButton(t("common.ok"), self)
        ok_btn.setProperty("role", "primary")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        ok_btn.setDefault(True)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)
