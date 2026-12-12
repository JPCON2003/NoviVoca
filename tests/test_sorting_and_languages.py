"""Tests for 40 predefined languages, RTL flags, custom languages, and locale-aware sorting."""

from __future__ import annotations

from novivoca.core.container import AppContainer
from novivoca.core.languages import PREDEFINED_LANGUAGES, detect_rtl_text
from novivoca.core.sorting import sort_texts_alphabetically


def test_40_predefined_languages_bilingual_and_rtl(app_container: AppContainer) -> None:
    assert len(PREDEFINED_LANGUAGES) == 40
    ar = app_container.language_repo.get_by_code("ar")
    he = app_container.language_repo.get_by_code("he")
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    assert ar is not None and ar.is_rtl is True
    assert he is not None and he.is_rtl is True
    assert pl is not None and pl.display_name("pl") == "Polski" and pl.display_name("en") == "Polish"
    assert en is not None and en.display_name("pl") == "Angielski" and en.display_name("en") == "English"
    assert detect_rtl_text("مرحبا") is True
    assert detect_rtl_text("שלום") is True
    assert detect_rtl_text("Polski") is False


def test_custom_other_language_creation_and_dedup(app_container: AppContainer) -> None:
    c1 = app_container.language_repo.get_or_create_custom("Swahili")
    c2 = app_container.language_repo.get_or_create_custom("  swahili ")
    assert c1.id == c2.id
    assert c1.is_custom is True
    assert c1.display_name("pl") == "Swahili"
    assert c1.display_name("en") == "Swahili"


def test_polish_alphabetical_sorting() -> None:
    words = ["żaba", "zamek", "źródło", "łąka", "las", "ćma", "czas", "ąb", "ab", "ób", "ob", "ślimak", "słoń"]
    result = sort_texts_alphabetically(words, key_func=lambda s: s, collation_locale="pl_PL")
    assert result == [
        "ab", "ąb", "czas", "ćma", "las", "łąka", "ob", "ób", "słoń", "ślimak", "zamek", "źródło", "żaba"
    ]


def test_unicode_fallback_deterministic_sorting() -> None:
    words = ["Δέλτα", "Άλφα", "Βήτα", "Γάμμα"]
    r1 = sort_texts_alphabetically(words, key_func=lambda s: s, collation_locale="")
    r2 = sort_texts_alphabetically(list(reversed(words)), key_func=lambda s: s, collation_locale="")
    assert r1 == r2
