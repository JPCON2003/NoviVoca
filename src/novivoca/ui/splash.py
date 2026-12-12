"""Minimalist theme-aware splash screen displaying the official NoviVoca logotype."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from novivoca.config.paths import get_branding_dir
from novivoca.theme.palette import DARK_PALETTE, LIGHT_PALETTE


class NoviVocaSplashScreen(QWidget):
    """Borderless minimalist splash screen shown strictly during real app/DB initialization."""

    def __init__(self, is_dark: bool) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self._palette = DARK_PALETTE if is_dark else LIGHT_PALETTE
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(500, 260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo_label = QLabel(self)
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_file = "logo_dark.png" if is_dark else "logo_light.png"
        logo_path = get_branding_dir() / logo_file
        if logo_path.exists():
            pm = QPixmap(str(logo_path))
            scaled = pm.scaledToWidth(370, Qt.TransformationMode.SmoothTransformation)
            logo_label.setPixmap(scaled)
        else:
            logo_label.setText("NoviVoca\nLearn. Practice. Master.")
            logo_label.setStyleSheet(
                f"color: {self._palette.text_primary}; font-size: 28px; font-weight: 700;"
            )
        layout.addWidget(logo_label)

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(self._palette.bg_base))
        painter.setPen(QPen(QColor(self._palette.border), 1.0))
        painter.drawPath(path)
        painter.end()
