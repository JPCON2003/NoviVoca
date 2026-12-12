"""Custom minimalist HiDPI QPainter chart widgets for Home and Statistics dashboards."""

from __future__ import annotations

import math
from typing import Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from novivoca.theme.palette import LIGHT_PALETTE, ThemePalette


class _BaseChart(QWidget):
    def __init__(self, empty_text: str = "No data", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette: ThemePalette = LIGHT_PALETTE
        self._empty_text = empty_text
        self.setMouseTracking(True)
        self.setMinimumHeight(210)

    def set_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_empty_text(self, text: str) -> None:
        self._empty_text = text
        self.update()

    def _draw_empty(self, painter: QPainter) -> None:
        painter.setPen(QColor(self._palette.text_secondary))
        font = QFont("Segoe UI", 10)
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._empty_text)


class DailyStudyBarChart(_BaseChart):
    """Bar chart showing active study minutes per day with hover tooltips."""

    def __init__(self, empty_text: str = "No data", parent: QWidget | None = None) -> None:
        super().__init__(empty_text, parent)
        # list of (label, seconds, tooltip_text)
        self._items: list[tuple[str, int, str]] = []
        self._bar_rects: list[tuple[QRectF, str]] = []
        self._hover_idx: int = -1

    def set_data(self, items: Sequence[tuple[str, int, str]]) -> None:
        self._items = list(items)
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        pos = event.position()
        hit = -1
        for idx, (rect, tip) in enumerate(self._bar_rects):
            # Hit full column height for effortless hover
            col_rect = QRectF(rect.x() - 4, 16, rect.width() + 8, self.height() - 36)
            if col_rect.contains(pos):
                hit = idx
                QToolTip.showText(event.globalPosition().toPoint(), tip, self)
                break
        if hit != self._hover_idx:
            self._hover_idx = hit
            self.update()
        if hit == -1:
            QToolTip.hideText()

    def leaveEvent(self, _event) -> None:  # type: ignore[override]
        self._hover_idx = -1
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._bar_rects.clear()

        if not self._items or all(sec <= 0 for _, sec, _ in self._items):
            # If weekly chart has labels with all zeros, still draw subtle baseline or empty message
            if not self._items:
                self._draw_empty(painter)
                painter.end()
                return
            max_sec = 60
            all_zero = True
        else:
            max_sec = max(sec for _, sec, _ in self._items)
            all_zero = False

        left_m, right_m, top_m, bottom_m = 46, 16, 18, 32
        w = self.width() - left_m - right_m
        h = self.height() - top_m - bottom_m
        if w <= 20 or h <= 20:
            painter.end()
            return

        # Horizontal grid lines (3 levels)
        grid_pen = QPen(QColor(p.chart_grid), 1.0)
        label_font = QFont("Segoe UI", 8)
        painter.setFont(label_font)

        max_min = max(1.0, math.ceil(max_sec / 60.0))
        for step in (0.0, 0.5, 1.0):
            y = top_m + h * (1.0 - step)
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(left_m, y), QPointF(left_m + w, y))
            val_min = int(round(max_min * step))
            painter.setPen(QColor(p.text_muted))
            painter.drawText(
                QRectF(0, y - 8, left_m - 8, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{val_min}m",
            )

        n = len(self._items)
        slot_w = w / max(1, n)
        bar_w = max(8.0, min(36.0, slot_w * 0.56))

        # Limit X-axis label density when showing 30-90 days
        label_step = max(1, math.ceil(n / 10))

        for i, (lbl, sec, tip) in enumerate(self._items):
            cx = left_m + (i + 0.5) * slot_w
            ratio = 0.0 if all_zero else min(1.0, (sec / 60.0) / max_min)
            bar_h = max(3.0, h * ratio) if sec > 0 else 2.0
            bx = cx - bar_w / 2.0
            by = top_m + h - bar_h
            rect = QRectF(bx, by, bar_w, bar_h)
            self._bar_rects.append((rect, tip))

            if sec > 0:
                color = QColor(p.accent_hover if i == self._hover_idx else p.accent)
            else:
                color = QColor(p.chart_empty)
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 4.0, 4.0)

            if i % label_step == 0 or i == n - 1:
                painter.setPen(QColor(p.text_secondary))
                painter.drawText(
                    QRectF(cx - 28, top_m + h + 6, 56, 20),
                    Qt.AlignmentFlag.AlignCenter,
                    lbl,
                )

        if all_zero:
            painter.setPen(QColor(p.text_muted))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(
                QRectF(left_m, top_m, w, h - 10),
                Qt.AlignmentFlag.AlignCenter,
                self._empty_text,
            )
        painter.end()


class AccuracyDonutChart(_BaseChart):
    """Minimalist donut chart comparing correct vs incorrect answers."""

    def __init__(self, empty_text: str = "No data", parent: QWidget | None = None) -> None:
        super().__init__(empty_text, parent)
        self._correct = 0
        self._wrong = 0
        self._correct_label = "Correct"
        self._wrong_label = "Wrong"

    def set_data(self, correct: int, wrong: int, correct_label: str, wrong_label: str) -> None:
        self._correct = max(0, correct)
        self._wrong = max(0, wrong)
        self._correct_label = correct_label
        self._wrong_label = wrong_label
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        total = self._correct + self._wrong
        if total <= 0:
            self._draw_empty(painter)
            painter.end()
            return

        w, h = self.width(), self.height()
        ring_diam = min(h - 44, w * 0.42, 150)
        cx = w * 0.28
        cy = h * 0.50
        rect = QRectF(cx - ring_diam / 2.0, cy - ring_diam / 2.0, ring_diam, ring_diam)
        thickness = max(14.0, ring_diam * 0.16)

        # Draw track
        painter.setPen(QPen(QColor(p.chart_empty), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        painter.drawArc(rect, 0, 360 * 16)

        correct_span = int(round((self._correct / total) * 360.0 * 16))
        wrong_span = 360 * 16 - correct_span

        # Wrong slice (red)
        if wrong_span > 0:
            painter.setPen(QPen(QColor(p.danger), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawArc(rect, 90 * 16 - correct_span, -wrong_span)

        # Correct slice (green)
        if correct_span > 0:
            painter.setPen(QPen(QColor(p.success), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawArc(rect, 90 * 16, -correct_span)

        # Center percentage
        pct = round((self._correct / total) * 100.0, 1)
        painter.setPen(QColor(p.text_primary))
        painter.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{pct:.1f}%")

        # Right-side clean legend
        lx = cx + ring_diam / 2.0 + 30
        ly = cy - 30
        for color, lbl, count in (
            (p.success, self._correct_label, self._correct),
            (p.danger, self._wrong_label, self._wrong),
        ):
            painter.setBrush(QColor(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(lx, ly + 4, 12, 12), 3, 3)

            painter.setPen(QColor(p.text_primary))
            painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
            painter.drawText(QRectF(lx + 20, ly, w - lx - 24, 20), Qt.AlignmentFlag.AlignVCenter, f"{lbl}: {count}")

            share = round((count / total) * 100.0, 1)
            painter.setPen(QColor(p.text_secondary))
            painter.setFont(QFont("Segoe UI", 8.5))
            painter.drawText(QRectF(lx + 20, ly + 18, w - lx - 24, 16), Qt.AlignmentFlag.AlignVCenter, f"{share:.1f}%")
            ly += 44

        painter.end()


class _LineChartBase(_BaseChart):
    """Shared interactive minimalist line + subtle area chart."""

    def __init__(self, empty_text: str = "No data", fixed_max: float | None = None, unit: str = "", parent: QWidget | None = None) -> None:
        super().__init__(empty_text, parent)
        self._points: list[tuple[str, float, str]] = []  # (x_label, value, tooltip)
        self._screen_pts: list[tuple[QPointF, str]] = []
        self._fixed_max = fixed_max
        self._unit = unit
        self._hover_idx = -1

    def set_data(self, points: Sequence[tuple[str, float, str]]) -> None:
        self._points = list(points)
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        pos = event.position()
        hit = -1
        best_dist = 20.0
        for idx, (pt, tip) in enumerate(self._screen_pts):
            dist = math.hypot(pos.x() - pt.x(), pos.y() - pt.y())
            if dist < best_dist:
                best_dist = dist
                hit = idx
        if hit != -1:
            QToolTip.showText(event.globalPosition().toPoint(), self._screen_pts[hit][1], self)
        else:
            QToolTip.hideText()
        if hit != self._hover_idx:
            self._hover_idx = hit
            self.update()

    def leaveEvent(self, _event) -> None:  # type: ignore[override]
        self._hover_idx = -1
        self.update()

    def _line_color(self) -> QColor:
        return QColor(self._palette.accent)

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        p = self._palette
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._screen_pts.clear()

        if not self._points:
            self._draw_empty(painter)
            painter.end()
            return

        left_m, right_m, top_m, bottom_m = 46, 20, 18, 32
        w = self.width() - left_m - right_m
        h = self.height() - top_m - bottom_m
        if w <= 20 or h <= 20:
            painter.end()
            return

        max_val = self._fixed_max if self._fixed_max is not None else max(1.0, max(v for _, v, _ in self._points))
        if self._fixed_max is None:
            max_val = max(1.0, math.ceil(max_val))

        grid_pen = QPen(QColor(p.chart_grid), 1.0)
        painter.setFont(QFont("Segoe UI", 8))

        for step in (0.0, 0.5, 1.0):
            y = top_m + h * (1.0 - step)
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(left_m, y), QPointF(left_m + w, y))
            val = int(round(max_val * step))
            painter.setPen(QColor(p.text_muted))
            painter.drawText(
                QRectF(0, y - 8, left_m - 8, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{val}{self._unit}",
            )

        n = len(self._points)
        pts: list[QPointF] = []
        for i, (_lbl, val, tip) in enumerate(self._points):
            x = left_m + (w * 0.5 if n == 1 else (i / (n - 1)) * w)
            ratio = max(0.0, min(1.0, val / max_val))
            y = top_m + h * (1.0 - ratio)
            pt = QPointF(x, y)
            pts.append(pt)
            self._screen_pts.append((pt, tip))

        line_col = self._line_color()

        # Subtle flat translucent fill under curve
        if len(pts) >= 2:
            area = QPainterPath()
            area.moveTo(pts[0].x(), top_m + h)
            for pt in pts:
                area.lineTo(pt)
            area.lineTo(pts[-1].x(), top_m + h)
            area.closeSubpath()
            fill_col = QColor(line_col)
            fill_col.setAlpha(28 if not p.is_dark else 36)
            painter.fillPath(area, fill_col)

            path = QPainterPath(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            painter.setPen(QPen(line_col, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        # Data dots & X-axis labels
        label_step = max(1, math.ceil(n / 8))
        for i, (pt, (lbl, val, _)) in enumerate(zip(pts, self._points)):
            r = 5.5 if i == self._hover_idx else 3.8
            dot_col = QColor(p.success) if (self._fixed_max == 100.0 and val >= 100.0) else line_col
            painter.setBrush(dot_col)
            painter.setPen(QPen(QColor(p.bg_card), 1.6))
            painter.drawEllipse(pt, r, r)

            if i % label_step == 0 or i == n - 1:
                painter.setPen(QColor(p.text_secondary))
                painter.drawText(
                    QRectF(pt.x() - 30, top_m + h + 6, 60, 20),
                    Qt.AlignmentFlag.AlignCenter,
                    lbl,
                )

        painter.end()


class ExamScoresLineChart(_LineChartBase):
    """Line chart of consecutive exam percentages (0–100%)."""

    def __init__(self, empty_text: str = "No data", parent: QWidget | None = None) -> None:
        super().__init__(empty_text=empty_text, fixed_max=100.0, unit="%", parent=parent)


class MasteryProgressChart(_LineChartBase):
    """Cumulative vocabulary mastery progress line chart."""

    def __init__(self, empty_text: str = "No data", parent: QWidget | None = None) -> None:
        super().__init__(empty_text=empty_text, fixed_max=None, unit="", parent=parent)

    def _line_color(self) -> QColor:
        return QColor(self._palette.success)
