"""Reusable 40-language selector with 'Other language' custom input support."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QWidget

from novivoca.database.repositories import LanguageRepository
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import Language

OTHER_LANGUAGE_SENTINEL = "__OTHER__"


class LanguageSelector(QWidget):
    """Dropdown of all 40 predefined languages (plus custom saved languages) + Other language input."""

    selection_changed = Signal()

    def __init__(
        self,
        language_repo: LanguageRepository,
        i18n: TranslationManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._repo = language_repo
        self._i18n = i18n

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.combo = QComboBox(self)
        self.combo.setMinimumWidth(190)

        self.custom_input = QLineEdit(self)
        self.custom_input.setVisible(False)
        self.custom_input.setMinimumWidth(160)

        layout.addWidget(self.combo, 1)
        layout.addWidget(self.custom_input, 1)

        self.combo.currentIndexChanged.connect(self._on_combo_changed)
        self.custom_input.textChanged.connect(lambda _: self.selection_changed.emit())

        self.reload_languages()

    def reload_languages(self, preserve_code: str | None = None) -> None:
        current_data = preserve_code if preserve_code is not None else self.combo.currentData()
        ui_lang = self._i18n.language

        self.combo.blockSignals(True)
        self.combo.clear()

        langs = self._repo.list_all()
        langs.sort(key=lambda l: l.display_name(ui_lang).casefold())
        for lang in langs:
            self.combo.addItem(lang.display_name(ui_lang), lang.code)

        self.combo.addItem(self._i18n.t("common.other_language"), OTHER_LANGUAGE_SENTINEL)
        self.custom_input.setPlaceholderText(self._i18n.t("common.enter_custom_language"))

        if current_data is not None:
            idx = self.combo.findData(current_data)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)
        self.combo.blockSignals(False)
        self._sync_custom_visibility()

    def _sync_custom_visibility(self) -> None:
        is_other = self.combo.currentData() == OTHER_LANGUAGE_SENTINEL
        self.custom_input.setVisible(is_other)

    def _on_combo_changed(self, _index: int) -> None:
        self._sync_custom_visibility()
        if self.custom_input.isVisible():
            self.custom_input.setFocus()
        self.selection_changed.emit()

    def set_language_code(self, code: str) -> None:
        idx = self.combo.findData(code)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)
        else:
            self.reload_languages(preserve_code=code)

    def is_other_selected(self) -> bool:
        return self.combo.currentData() == OTHER_LANGUAGE_SENTINEL

    def selected_code(self) -> Optional[str]:
        data = self.combo.currentData()
        if data == OTHER_LANGUAGE_SENTINEL:
            return None
        return str(data) if data is not None else None

    def resolve_language(self) -> Optional[Language]:
        """Resolve selected predefined language or create/lookup the typed custom language."""
        if self.is_other_selected():
            text = self.custom_input.text().strip()
            if not text:
                return None
            lang = self._repo.get_or_create_custom(text)
            self.reload_languages(preserve_code=lang.code)
            self.custom_input.clear()
            return lang
        code = self.selected_code()
        if not code:
            return None
        return self._repo.get_by_code(code)
