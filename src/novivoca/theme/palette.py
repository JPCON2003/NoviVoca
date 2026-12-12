"""Official NoviVoca Light and Dark color palettes.

The Dark theme base background (#080B10) is measured directly from the uniform
background pixels of the official NoviVoca dark logotype (assets/branding/logo_dark.png).
"""

from __future__ import annotations

from dataclasses import dataclass

from novivoca.config.constants import DARK_LOGO_BASE_HEX


@dataclass(frozen=True)
class ThemePalette:
    name: str  # 'light' | 'dark'
    is_dark: bool

    # Surfaces
    bg_base: str
    bg_sidebar: str
    bg_card: str
    bg_surface_alt: str
    bg_input: str
    bg_hover: str
    bg_selected: str

    # Borders
    border: str
    border_strong: str

    # Text
    text_primary: str
    text_secondary: str
    text_muted: str
    text_on_accent: str

    # Brand & semantic accents
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str
    accent_light: str
    navy: str

    success: str
    success_soft: str
    success_border: str

    danger: str
    danger_soft: str
    danger_border: str

    warning: str
    warning_soft: str
    warning_border: str

    # Chart grid
    chart_grid: str
    chart_empty: str


LIGHT_PALETTE = ThemePalette(
    name="light",
    is_dark=False,
    bg_base="#FFFFFF",
    bg_sidebar="#F8FAFC",
    bg_card="#FFFFFF",
    bg_surface_alt="#F8FAFC",
    bg_input="#FFFFFF",
    bg_hover="#F1F5F9",
    bg_selected="#EFF6FF",
    border="#E2E8F0",
    border_strong="#CBD5E1",
    text_primary="#172B4D",
    text_secondary="#64748B",
    text_muted="#94A3B8",
    text_on_accent="#FFFFFF",
    accent="#2455D6",
    accent_hover="#1D46B5",
    accent_pressed="#173896",
    accent_soft="#EFF6FF",
    accent_light="#93C5FD",
    navy="#172B4D",
    success="#16A34A",
    success_soft="#F0FDF4",
    success_border="#BBF7D0",
    danger="#DC2626",
    danger_soft="#FEF2F2",
    danger_border="#FECACA",
    warning="#D97706",
    warning_soft="#FFFBEB",
    warning_border="#FDE68A",
    chart_grid="#E2E8F0",
    chart_empty="#E2E8F0",
)

# Dark theme anchored strictly on #080B10 extracted from official dark logotype
DARK_PALETTE = ThemePalette(
    name="dark",
    is_dark=True,
    bg_base=DARK_LOGO_BASE_HEX,       # #080B10 (exact dark logo background)
    bg_sidebar=DARK_LOGO_BASE_HEX,    # #080B10
    bg_card="#0F141D",                # subtly lighter shade of #080B10 for hierarchy
    bg_surface_alt="#131924",
    bg_input="#0B1017",
    bg_hover="#18202F",
    bg_selected="#112040",
    border="#1C2536",
    border_strong="#2A384F",
    text_primary="#F8FAFC",
    text_secondary="#94A3B8",
    text_muted="#64748B",
    text_on_accent="#FFFFFF",
    accent="#2455D6",
    accent_hover="#3465E8",
    accent_pressed="#1D46B5",
    accent_soft="#101E3A",
    accent_light="#93C5FD",
    navy="#172B4D",
    success="#16A34A",
    success_soft="#0C2418",
    success_border="#166534",
    danger="#DC2626",
    danger_soft="#291115",
    danger_border="#7F1D1D",
    warning="#F59E0B",
    warning_soft="#261B0A",
    warning_border="#78350F",
    chart_grid="#1C2536",
    chart_empty="#1C2536",
)
