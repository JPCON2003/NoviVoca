"""Visual 5+5 progress indicators: 5-dot word mastery and 5-slot exam streak."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from novivoca.theme.palette import LIGHT_PALETTE, ThemePalette


class FiveDotIndicator(QWidget):
    """Renders 5 crisp graphical dots showing a word's consecutive correct count (0..5)."""

    def __init__(self, count: int = 0, dot_size: int = 16, spacing: int = 10, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._count = max(0, min(5, count))
        self._dot_size = dot_size
        self._spacing = spacing
        self._palette: ThemePalette = LIGHT_PALETTE
        total_w = 5 * dot_size + 4 * spacing + 4
        self.setFixedSize(QSize(total_w, dot_size + 4))

    def set_count(self, count: int) -> None:
        self._count = max(0, min(5, count))
        self.update()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        y = 2.0
        for i in range(5):
            x = 2.0 + i * (self._dot_size + self._spacing)
            rect = QRectF(x, y, self._dot_size, self._dot_size)
            if i < self._count:
                fill_color = QColor(p.success if self._count == 5 else p.accent)
                painter.setBrush(fill_color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(rect)
            else:
                painter.setBrush(QColor(p.bg_hover))
                painter.setPen(QPen(QColor(p.border_strong), 1.5))
                painter.drawEllipse(rect)
        painter.end()


class FiveExamIndicator(QWidget):
    """Renders 5 rounded pills showing consecutive 10/10 exam progress (0..5)."""

    def __init__(
        self,
        streak: int = 0,
        passed_lesson: bool = False,
        compact: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._streak = max(0, min(5, streak))
        self._passed_lesson = passed_lesson
        self._compact = compact
        self._palette: ThemePalette = LIGHT_PALETTE
        if compact:
            self.setFixedSize(QSize(130, 14))
        else:
            self.setMinimumHeight(24)
            self.setMinimumWidth(220)

    def set_streak(self, streak: int, passed_lesson: bool = False) -> None:
        self._streak = max(0, min(5, streak))
        self._passed_lesson = passed_lesson
        self.update()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        gap = 5 if self._compact else 8
        total_w = self.width()
        h = self.height() - 2
        seg_w = max(8.0, (total_w - 4 * gap - 2) / 5.0)
        filled_count = 5 if self._passed_lesson else self._streak

        for i in range(5):
            x = 1.0 + i * (seg_w + gap)
            rect = QRectF(x, 1.0, seg_w, h)
            radius = h / 2.0
            if i < filled_count:
                painter.setBrush(QColor(p.success))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(rect, radius, radius)
            else:
                painter.setBrush(QColor(p.bg_hover))
                painter.setPen(QPen(QColor(p.border_strong), 1.0))
                painter.drawRoundedRect(rect, radius, radius)
        painter.end()
