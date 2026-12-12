"""Windows 11 styled confirmation, message, and choice dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from novivoca.theme.manager import ThemeManager
from novivoca.ui.icons import render_svg_pixmap


class StyledDialog(QDialog):
    """Base modal dialog that automatically applies Windows 11 DWM titlebar styling."""

    def __init__(self, theme_manager: ThemeManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme_manager = theme_manager
        self.setModal(True)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._theme_manager.style_window(self)


def show_confirm_dialog(
    parent: QWidget,
    theme_manager: ThemeManager,
    title: str,
    body: str,
    confirm_text: str,
    cancel_text: str,
    destructive: bool = False,
) -> bool:
    dlg = StyledDialog(theme_manager, parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(440)
    dlg.setMaximumWidth(560)

    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(24, 22, 24, 20)
    layout.setSpacing(16)

    top_row = QHBoxLayout()
    top_row.setSpacing(12)
    icon_lbl = QLabel(dlg)
    p = theme_manager.palette
    icon_color = p.danger if destructive else p.accent
    icon_lbl.setPixmap(render_svg_pixmap("alert", icon_color, 24))
    icon_lbl.setAlignment(Qt.AlignmentFlag.AlignTop)

    text_col = QVBoxLayout()
    text_col.setSpacing(8)
    title_lbl = QLabel(title, dlg)
    title_lbl.setProperty("role", "section_title")
    title_lbl.setWordWrap(True)

    body_lbl = QLabel(body, dlg)
    body_lbl.setProperty("role", "muted")
    body_lbl.setWordWrap(True)
    body_lbl.setStyleSheet(f"color: {p.text_primary}; font-size: 13px;")

    text_col.addWidget(title_lbl)
    text_col.addWidget(body_lbl)
    top_row.addWidget(icon_lbl)
    top_row.addLayout(text_col, 1)
    layout.addLayout(top_row)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    cancel_btn = QPushButton(cancel_text, dlg)
    cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    cancel_btn.clicked.connect(dlg.reject)

    ok_btn = QPushButton(confirm_text, dlg)
    ok_btn.setProperty("role", "danger_solid" if destructive else "primary")
    ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    ok_btn.clicked.connect(dlg.accept)
    ok_btn.setDefault(True)

    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(ok_btn)
    layout.addLayout(btn_row)

    return dlg.exec() == QDialog.DialogCode.Accepted


def show_message_dialog(
    parent: QWidget,
    theme_manager: ThemeManager,
    title: str,
    body: str,
    ok_text: str = "OK",
    kind: str = "info",  # 'info' | 'success' | 'warning' | 'error'
) -> None:
    dlg = StyledDialog(theme_manager, parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(420)
    dlg.setMaximumWidth(560)

    p = theme_manager.palette
    icon_map = {
        "info": ("alert", p.accent),
        "success": ("check_circle", p.success),
        "warning": ("alert", p.warning),
        "error": ("alert", p.danger),
    }
    icon_name, icon_color = icon_map.get(kind, ("alert", p.accent))

    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(24, 22, 24, 20)
    layout.setSpacing(16)

    top_row = QHBoxLayout()
    top_row.setSpacing(12)
    icon_lbl = QLabel(dlg)
    icon_lbl.setPixmap(render_svg_pixmap(icon_name, icon_color, 24))
    icon_lbl.setAlignment(Qt.AlignmentFlag.AlignTop)

    text_col = QVBoxLayout()
    text_col.setSpacing(8)
    title_lbl = QLabel(title, dlg)
    title_lbl.setProperty("role", "section_title")
    title_lbl.setWordWrap(True)

    body_lbl = QLabel(body, dlg)
    body_lbl.setWordWrap(True)
    body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    text_col.addWidget(title_lbl)
    text_col.addWidget(body_lbl)
    top_row.addWidget(icon_lbl)
    top_row.addLayout(text_col, 1)
    layout.addLayout(top_row)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    ok_btn = QPushButton(ok_text, dlg)
    ok_btn.setProperty("role", "primary")
    ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    ok_btn.clicked.connect(dlg.accept)
    ok_btn.setDefault(True)
    btn_row.addWidget(ok_btn)
    layout.addLayout(btn_row)

    dlg.exec()


def show_repeat_choice_dialog(
    parent: QWidget,
    theme_manager: ThemeManager,
    title: str,
    body: str,
    learn_text: str,
    exam_text: str,
    cancel_text: str,
) -> str | None:
    """Ask user how to repeat an already-passed lesson ('learning' | 'exam' | None)."""
    dlg = StyledDialog(theme_manager, parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(460)
    choice: dict[str, str | None] = {"value": None}

    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(24, 22, 24, 20)
    layout.setSpacing(16)

    title_lbl = QLabel(title, dlg)
    title_lbl.setProperty("role", "section_title")
    body_lbl = QLabel(body, dlg)
    body_lbl.setWordWrap(True)
    layout.addWidget(title_lbl)
    layout.addWidget(body_lbl)

    learn_btn = QPushButton(learn_text, dlg)
    learn_btn.setProperty("role", "primary")
    learn_btn.setCursor(Qt.CursorShape.PointingHandCursor)

    exam_btn = QPushButton(exam_text, dlg)
    exam_btn.setCursor(Qt.CursorShape.PointingHandCursor)

    cancel_btn = QPushButton(cancel_text, dlg)
    cancel_btn.setProperty("role", "ghost")
    cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)

    def _pick(val: str) -> None:
        choice["value"] = val
        dlg.accept()

    learn_btn.clicked.connect(lambda: _pick("learning"))
    exam_btn.clicked.connect(lambda: _pick("exam"))
    cancel_btn.clicked.connect(dlg.reject)

    layout.addWidget(learn_btn)
    layout.addWidget(exam_btn)
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(cancel_btn)
    layout.addLayout(row)

    dlg.exec()
    return choice["value"]
