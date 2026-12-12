"""Locale-aware and deterministic Unicode alphabetical sorting for vocabulary items."""

from __future__ import annotations

import unicodedata
from functools import cmp_to_key
from typing import Callable, Iterable, TypeVar

T = TypeVar("T")


def _unicode_fallback_key(text: str) -> tuple[str, str]:
    """Deterministic Unicode normalization fallback key (NFC + casefold + original tiebreaker)."""
    nfc = unicodedata.normalize("NFC", text.strip())
    return (nfc.casefold(), nfc)


def sort_texts_alphabetically(
    items: Iterable[T],
    key_func: Callable[[T], str],
    collation_locale: str = "",
) -> list[T]:
    """Sort items alphabetically according to the source language's collation rules.

    Uses Qt's ICU-backed QCollator when a valid locale is supplied and falls back
    deterministically to Unicode NFC casefolded ordering for custom languages.
    """
    item_list = list(items)
    if len(item_list) <= 1:
        return item_list

    if collation_locale:
        try:
            from PySide6.QtCore import QCollator, QLocale, Qt

            locale = QLocale(collation_locale)
            if locale != QLocale.c():
                collator = QCollator(locale)
                collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                collator.setNumericMode(True)

                def _cmp(a: T, b: T) -> int:
                    ta = unicodedata.normalize("NFC", key_func(a).strip())
                    tb = unicodedata.normalize("NFC", key_func(b).strip())
                    res = collator.compare(ta, tb)
                    if res != 0:
                        return res
                    # Deterministic tie-breaker for identical case-insensitive strings
                    if ta < tb:
                        return -1
                    if ta > tb:
                        return 1
                    return 0

                return sorted(item_list, key=cmp_to_key(_cmp))
        except Exception:
            pass

    return sorted(item_list, key=lambda x: _unicode_fallback_key(key_func(x)))
