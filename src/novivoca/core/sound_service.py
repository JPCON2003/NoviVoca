"""Subtle optional desktop sound feedback service (Windows async WAV playback)."""

from __future__ import annotations

import sys
from pathlib import Path

from novivoca.config.constants import SETTING_SOUNDS_ENABLED
from novivoca.config.paths import get_sounds_dir
from novivoca.database.repositories import SettingsRepository


class SoundService:
    """Plays non-blocking subtle chimes when enabled in Settings."""

    def __init__(self, settings_repo: SettingsRepository) -> None:
        self.settings_repo = settings_repo
        self._correct_path = get_sounds_dir() / "correct.wav"
        self._wrong_path = get_sounds_dir() / "wrong.wav"

    def is_enabled(self) -> bool:
        return self.settings_repo.get_bool(SETTING_SOUNDS_ENABLED, default=True)

    def _play(self, wav_path: Path) -> None:
        if not self.is_enabled() or not wav_path.exists():
            return
        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(
                    str(wav_path),
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
            except Exception:
                pass

    def play_correct(self) -> None:
        self._play(self._correct_path)

    def play_wrong(self) -> None:
        self._play(self._wrong_path)
