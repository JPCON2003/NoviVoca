"""Filesystem path resolution for development and PyInstaller frozen builds."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def get_app_root() -> Path:
    """Return the root directory containing the `assets/` folder.

    Works both when running from source and when frozen with PyInstaller.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    # src/novivoca/config/paths.py -> project root is 4 levels up
    return Path(__file__).resolve().parents[3]


def get_assets_dir() -> Path:
    return get_app_root() / "assets"


def get_branding_dir() -> Path:
    return get_assets_dir() / "branding"


def get_sounds_dir() -> Path:
    return get_assets_dir() / "sounds"


def get_user_data_dir() -> Path:
    """Return the persistent Windows user data directory (%LOCALAPPDATA%\\NoviVoca).

    Never stores user databases inside the install directory, repository, or PyInstaller temp dir.
    """
    override = os.environ.get("NOVIVOCA_DATA_DIR")
    if override:
        base = Path(override)
    else:
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            base = Path(local_app_data) / "NoviVoca"
        else:
            base = Path.home() / ".local" / "share" / "NoviVoca"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_database_path() -> Path:
    return get_user_data_dir() / "novivoca.db"


def get_backups_dir() -> Path:
    backups = get_user_data_dir() / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    return backups
