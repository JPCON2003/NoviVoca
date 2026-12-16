"""Live translation manager with instant Polish/English switching."""

from __future__ import annotations

from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from novivoca.config.constants import SETTING_UI_LANGUAGE
from novivoca.database.repositories import SettingsRepository
from novivoca.i18n.en import TRANSLATIONS_EN
from novivoca.i18n.pl import TRANSLATIONS_PL

_CATALOGS: dict[str, dict[str, str]] = {
    "pl": TRANSLATIONS_PL,
    "en": TRANSLATIONS_EN,
}


def format_word_count(count: int, lang: str = "pl") -> str:
    """Format vocabulary count with proper Polish or English pluralization."""
    n = abs(int(count))
    if lang == "pl":
        if n == 1:
            unit = "słówko"
        elif 2 <= (n % 10) <= 4 and not (12 <= (n % 100) <= 14):
            unit = "słówka"
        else:
            unit = "słówek"
        return f"{count} {unit}"
    unit = "word" if n == 1 else "words"
    return f"{count} {unit}"


def format_duration(seconds: int, lang: str = "pl") -> str:
    """Format active seconds cleanly as e.g. '2h 15m', '12m 30s', or '45s'."""
    sec = max(0, int(seconds))
    hours = sec // 3600
    minutes = (sec % 3600) // 60
    rem = sec % 60
    if hours > 0:
        if lang == "pl":
            return f"{hours} godz. {minutes} min"
        return f"{hours}h {minutes}m"
    if minutes > 0:
        return f"{minutes}m {rem:02d}s"
    return f"{rem}s"


def format_iso_date(iso_str: str | None) -> str:
    """Convert UTC ISO timestamp to user's local timezone for display (YYYY-MM-DD HH:MM)."""
    if not iso_str:
        return "—"
    raw = iso_str.strip()
    try:
        if raw.endswith("Z"):
            dt = datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            local_dt = dt.astimezone()
            return local_dt.strftime("%Y-%m-%d %H:%M")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is not None:
            return dt.astimezone().strftime("%Y-%m-%d %H:%M")
        return dt.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        if len(raw) >= 16:
            return f"{raw[:10]} {raw[11:16]}"
        return raw[:10]


class TranslationManager(QObject):
    """Provides reactive translations and persists the chosen UI language."""

    language_changed = Signal(str)

    def __init__(self, settings_repo: SettingsRepository) -> None:
        super().__init__()
        self._settings_repo = settings_repo
        saved = settings_repo.get(SETTING_UI_LANGUAGE, "pl")
        self._lang = saved if saved in _CATALOGS else "pl"

    @property
    def language(self) -> str:
        return self._lang

    def set_language(self, lang_code: str) -> None:
        if lang_code not in _CATALOGS:
            return
        if lang_code == self._lang:
            return
        self._lang = lang_code
        self._settings_repo.set(SETTING_UI_LANGUAGE, lang_code)
        self.language_changed.emit(lang_code)

    def reload_from_db(self) -> None:
        saved = self._settings_repo.get(SETTING_UI_LANGUAGE, "pl")
        target = saved if saved in _CATALOGS else "pl"
        self._lang = target
        self.language_changed.emit(self._lang)

    def t(self, key: str, **kwargs: object) -> str:
        catalog = _CATALOGS.get(self._lang, TRANSLATIONS_PL)
        text = catalog.get(key) or TRANSLATIONS_EN.get(key) or key
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError):
                return text
        return text
