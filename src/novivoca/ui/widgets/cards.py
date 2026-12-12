"""Reusable card, metric, badge, and empty-state components."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from novivoca.ui.icons import render_svg_pixmap


class MetricCard(QFrame):
    """Minimalist KPI metric card displaying a label, prominent value, and optional subtitle."""

    def __init__(self, label: str = "", value: str = "0", subtext: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumHeight(88)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        self.label_lbl = QLabel(label, self)
        self.label_lbl.setProperty("role", "kpi_label")
        self.label_lbl.setWordWrap(True)

        self.value_lbl = QLabel(value, self)
        self.value_lbl.setProperty("role", "kpi_value")

        self.sub_lbl = QLabel(subtext, self)
        self.sub_lbl.setProperty("role", "muted")
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setVisible(bool(subtext))

        layout.addWidget(self.label_lbl)
        layout.addWidget(self.value_lbl)
        layout.addWidget(self.sub_lbl)
        layout.addStretch(1)

    def set_data(self, label: str, value: str, subtext: str = "") -> None:
        self.label_lbl.setText(label)
        self.value_lbl.setText(value)
        self.sub_lbl.setText(subtext)
        self.sub_lbl.setVisible(bool(subtext))

    def set_value_color(self, color_hex: str | None) -> None:
        if color_hex:
            self.value_lbl.setStyleSheet(f"color: {color_hex};")
        else:
            self.value_lbl.setStyleSheet("")


class SectionCard(QFrame):
    """Container card with consistent rounded border and internal padding."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(20, 18, 20, 18)
        self._root.setSpacing(14)

        self._header_row = QHBoxLayout()
        self._header_row.setContentsMargins(0, 0, 0, 0)
        self.title_lbl = QLabel(title, self)
        self.title_lbl.setProperty("role", "section_title")
        self._header_row.addWidget(self.title_lbl)
        self._header_row.addStretch(1)

        self._header_widget = QWidget(self)
        self._header_widget.setLayout(self._header_row)
        self._header_widget.setVisible(bool(title))
        self._root.addWidget(self._header_widget)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(12)
        self._root.addLayout(self.body_layout)

    def set_title(self, title: str) -> None:
        self.title_lbl.setText(title)
        self._header_widget.setVisible(bool(title))

    def add_header_widget(self, widget: QWidget) -> None:
        self._header_row.addWidget(widget)
        self._header_widget.setVisible(True)


class StatusBadge(QLabel):
    """Semantic rounded pill badge for lesson statuses."""

    def __init__(self, text: str = "", badge_type: str = "not_started", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setProperty("role", "badge")
        self.set_status(text, badge_type)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def set_status(self, text: str, badge_type: str) -> None:
        self.setText(text)
        self.setProperty("badge", badge_type)
        self.style().unpolish(self)
        self.style().polish(self)


class EmptyStateWidget(QFrame):
    """Clean centered empty state card with linear icon, heading, description, and optional CTA."""

    def __init__(
        self,
        icon_name: str = "lessons",
        title: str = "",
        description: str = "",
        button_text: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")
        self._icon_name = icon_name

        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 40, 36, 40)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_lbl = QLabel(title, self)
        self.title_lbl.setProperty("role", "section_title")
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.desc_lbl = QLabel(description, self)
        self.desc_lbl.setProperty("role", "muted")
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setMaximumWidth(460)
        self.desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.cta_btn = QPushButton(button_text, self)
        self.cta_btn.setProperty("role", "primary")
        self.cta_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cta_btn.setVisible(bool(button_text))

        layout.addWidget(self.icon_lbl)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.desc_lbl)
        layout.addSpacing(8)
        layout.addWidget(self.cta_btn, 0, Qt.AlignmentFlag.AlignCenter)

    def set_content(self, title: str, description: str, button_text: str = "", icon_color: str = "#64748B") -> None:
        self.icon_lbl.setPixmap(render_svg_pixmap(self._icon_name, icon_color, 36))
        self.title_lbl.setText(title)
        self.desc_lbl.setText(description)
        self.cta_btn.setText(button_text)
        self.cta_btn.setVisible(bool(button_text))
