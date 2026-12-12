"""Live translation manager with instant Polish/English switching."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from novivoca.config.constants import SETTING_UI_LANGUAGE
from novivoca.database.repositories import SettingsRepository
from novivoca.i18n.en import TRANSLATIONS_EN
from novivoca.i18n.pl import TRANSLATIONS_PL

_CATALOGS: dict[str, dict[str, str]] = {
    "pl": TRANSLATIONS_PL,
    "en": TRANSLATIONS_EN,
}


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
    """Format UTC ISO timestamp cleanly for table/card display (YYYY-MM-DD HH:MM)."""
    if not iso_str:
        return "—"
    if len(iso_str) >= 16:
        return f"{iso_str[:10]} {iso_str[11:16]}"
    return iso_str[:10]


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
