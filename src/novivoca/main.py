"""Application entry point for NoviVoca v1.1.0 with single-instance lock."""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from novivoca import APP_NAME, __version__
from novivoca.config.constants import SETTING_THEME
from novivoca.config.paths import get_branding_dir, get_database_path
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager
from novivoca.theme.manager import ThemeManager
from novivoca.theme.system_theme import detect_windows_dark_mode
from novivoca.ui.main_window import MainWindow
from novivoca.ui.splash import NoviVocaSplashScreen


def _instance_server_name(db_path: Path) -> str:
    """Scope the single-instance lock per database directory so isolated tests don't collide."""
    digest = hashlib.sha256(str(db_path.resolve()).lower().encode("utf-8")).hexdigest()[:12]
    return f"NoviVoca_SingleInstance_{digest}"


def _try_notify_running_instance(server_name: str) -> bool:
    """If another NoviVoca instance owns `server_name`, ask it to activate and return True."""
    try:
        from PySide6.QtNetwork import QLocalSocket

        sock = QLocalSocket()
        sock.connectToServer(server_name)
        if sock.waitForConnected(250):
            sock.write(b"ACTIVATE")
            sock.flush()
            sock.waitForBytesWritten(250)
            sock.disconnectFromServer()
            return True
    except Exception:
        pass
    return False


def _start_instance_server(server_name: str, window: MainWindow):
    """Listen for subsequent NoviVoca launches and bring the existing window to front."""
    try:
        from PySide6.QtNetwork import QLocalServer

        QLocalServer.removeServer(server_name)
        server = QLocalServer(window)
        if server.listen(server_name):
            def _on_new_connection() -> None:
                client = server.nextPendingConnection()
                if client is not None:
                    client.waitForReadyRead(200)
                    client.disconnectFromServer()
                    client.deleteLater()
                window.bring_to_front()

            server.newConnection.connect(_on_new_connection)
            return server
    except Exception:
        pass
    return None


def _detect_initial_dark_mode(db_path: Path) -> bool:
    """Fast pre-init check of saved theme (falls back to Windows system theme on first run)."""
    if db_path.exists():
        conn = None
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?;", (SETTING_THEME,)
            ).fetchone()
            if row:
                mode = str(row[0])
                if mode == "dark":
                    return True
                if mode == "light":
                    return False
        except sqlite3.Error:
            pass
        finally:
            if conn is not None:
                conn.close()
    return detect_windows_dark_mode()


def _set_windows_app_user_model_id() -> None:
    """Ensure Windows taskbar pins & displays the official NoviVoca NV icon properly."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NoviVoca.Desktop.App.1.1")
        except Exception:
            pass


def main() -> int:
    _set_windows_app_user_model_id()

    # Enable smooth HiDPI scaling on Windows 11 monitors
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setFont(QFont("Segoe UI", 10))

    db_path = get_database_path()
    server_name = _instance_server_name(db_path)
    if _try_notify_running_instance(server_name):
        return 0

    icon_path = get_branding_dir() / "icon_nv.ico"
    if not icon_path.exists():
        icon_path = get_branding_dir() / "icon_nv_256.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    # Display minimalist splash screen strictly during real DB + window initialization (no fake delay)
    splash = NoviVocaSplashScreen(is_dark=_detect_initial_dark_mode(db_path))
    screen_geo = app.primaryScreen().availableGeometry()
    splash.move(
        screen_geo.center().x() - splash.width() // 2,
        screen_geo.center().y() - splash.height() // 2,
    )
    splash.show()
    app.processEvents()

    # Real initialization: SQLite connection, migrations, managers, and main window
    container = AppContainer(db_path)
    i18n = TranslationManager(container.settings_repo)
    theme_manager = ThemeManager(container.settings_repo)
    theme_manager.apply()

    window = MainWindow(container, i18n, theme_manager)
    _instance_server = _start_instance_server(server_name, window)
    window.show()
    splash.close()

    exit_code = app.exec()
    if _instance_server is not None:
        _instance_server.close()
    container.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
