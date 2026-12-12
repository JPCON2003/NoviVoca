"""Windows 11 system theme detection and native DWM titlebar styling."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QWidget

from novivoca.theme.palette import ThemePalette


def detect_windows_dark_mode() -> bool:
    """Detect whether Windows 10/11 Apps theme is set to Dark mode."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(value) == 0
    except OSError:
        return False


def _hex_to_colorref(hex_color: str) -> int:
    """Convert #RRGGBB to Win32 COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip("#")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_windows_titlebar_theme(widget: QWidget, palette: ThemePalette) -> None:
    """Apply Windows 11 native immersive dark titlebar and matching caption color."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        hwnd = int(widget.winId())
        if not hwnd:
            return
        dwmapi = ctypes.windll.dwmapi

        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        dark_val = ctypes.c_int(1 if palette.is_dark else 0)
        dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_int(20),
            ctypes.byref(dark_val),
            ctypes.sizeof(dark_val),
        )

        # DWMWA_CAPTION_COLOR = 35 (Windows 11 Build 22000+)
        caption_color = ctypes.c_int(_hex_to_colorref(palette.bg_base))
        dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_int(35),
            ctypes.byref(caption_color),
            ctypes.sizeof(caption_color),
        )

        # DWMWA_TEXT_COLOR = 36
        text_color = ctypes.c_int(_hex_to_colorref(palette.text_primary))
        dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_int(36),
            ctypes.byref(text_color),
            ctypes.sizeof(text_color),
        )
    except Exception:
        # Gracefully ignore on older Windows builds or headless test environments
        pass
