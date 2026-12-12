"""Theme manager supporting Light, Dark (#080B10), and live Windows System mode."""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from novivoca.config.constants import SETTING_THEME
from novivoca.database.repositories import SettingsRepository
from novivoca.theme.palette import DARK_PALETTE, LIGHT_PALETTE, ThemePalette
from novivoca.theme.stylesheet import build_stylesheet
from novivoca.theme.system_theme import apply_windows_titlebar_theme, detect_windows_dark_mode

VALID_THEME_MODES = ("light", "dark", "system")


class ThemeManager(QObject):
    """Applies themes immediately and tracks OS dark/light changes in System mode."""

    theme_changed = Signal(object)  # emits ThemePalette

    def __init__(self, settings_repo: SettingsRepository) -> None:
        super().__init__()
        self._settings_repo = settings_repo
        saved = settings_repo.get(SETTING_THEME, "system")
        self._mode = saved if saved in VALID_THEME_MODES else "system"
        self._palette = self._resolve_palette(self._mode)

        # Light OS theme watcher for instant reaction when Windows theme toggles
        self._system_watcher = QTimer(self)
        self._system_watcher.setInterval(2500)
        self._system_watcher.timeout.connect(self._check_system_theme)
        self._system_watcher.start()

        app = QApplication.instance()
        if app is not None:
            try:
                app.styleHints().colorSchemeChanged.connect(lambda _scheme: self._check_system_theme())
            except Exception:
                pass

    @staticmethod
    def _resolve_palette(mode: str) -> ThemePalette:
        if mode == "dark":
            return DARK_PALETTE
        if mode == "light":
            return LIGHT_PALETTE
        return DARK_PALETTE if detect_windows_dark_mode() else LIGHT_PALETTE

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def palette(self) -> ThemePalette:
        return self._palette

    def _apply_to_app(self) -> None:
        app = QApplication.instance()
        if app is None:
            return
        p = self._palette
        app.setStyleSheet(build_stylesheet(p))

        # Keep QPalette aligned with our exact theme colors (for native popups & menus)
        qpal = QPalette()
        qpal.setColor(QPalette.ColorRole.Window, QColor(p.bg_base))
        qpal.setColor(QPalette.ColorRole.WindowText, QColor(p.text_primary))
        qpal.setColor(QPalette.ColorRole.Base, QColor(p.bg_input))
        qpal.setColor(QPalette.ColorRole.AlternateBase, QColor(p.bg_surface_alt))
        qpal.setColor(QPalette.ColorRole.Text, QColor(p.text_primary))
        qpal.setColor(QPalette.ColorRole.Button, QColor(p.bg_card))
        qpal.setColor(QPalette.ColorRole.ButtonText, QColor(p.text_primary))
        qpal.setColor(QPalette.ColorRole.Highlight, QColor(p.accent))
        qpal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
        qpal.setColor(QPalette.ColorRole.PlaceholderText, QColor(p.text_muted))
        app.setPalette(qpal)

        for top_widget in app.topLevelWidgets():
            if isinstance(top_widget, QWidget):
                apply_windows_titlebar_theme(top_widget, p)

    def apply(self) -> None:
        self._palette = self._resolve_palette(self._mode)
        self._apply_to_app()
        self.theme_changed.emit(self._palette)

    def set_mode(self, mode: str) -> None:
        if mode not in VALID_THEME_MODES:
            return
        self._mode = mode
        self._settings_repo.set(SETTING_THEME, mode)
        self.apply()

    def reload_from_db(self) -> None:
        saved = self._settings_repo.get(SETTING_THEME, "system")
        self._mode = saved if saved in VALID_THEME_MODES else "system"
        self.apply()

    def style_window(self, widget: QWidget) -> None:
        apply_windows_titlebar_theme(widget, self._palette)

    def _check_system_theme(self) -> None:
        if self._mode != "system":
            return
        resolved = self._resolve_palette("system")
        if resolved.name != self._palette.name:
            self._palette = resolved
            self._apply_to_app()
            self.theme_changed.emit(self._palette)
