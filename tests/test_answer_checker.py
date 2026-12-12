"""Tests for strict local answer checking (Section 19)."""

from __future__ import annotations

import unicodedata

from novivoca.core.answer_checker import check_answer


def test_case_and_whitespace_normalization() -> None:
    assert check_answer("  shares  ", "Shares", target_language_code="en") is True
    assert check_answer("BALANCE   SHEET", "Balance sheet", target_language_code="en") is True
    assert check_answer("  ", "Shares", target_language_code="en") is False


def test_unicode_nfc_and_diacritics_preserved() -> None:
    # Decomposed NFD matches composed NFC
    nfd = unicodedata.normalize("NFD", "Płynność")
    assert check_answer(nfd, "Płynność", target_language_code="pl") is True
    # Missing diacritics MUST NOT be accepted
    assert check_answer("Plynnosc", "Płynność", target_language_code="pl") is False
    assert check_answer("uber", "über", target_language_code="de") is False
    assert check_answer("cafe", "café", target_language_code="fr") is False


def test_rejects_typos_synonyms_partials_and_article_stripping() -> None:
    # No typo forgiveness
    assert check_answer("Shraes", "Shares", target_language_code="en") is False
    # No unconfigured synonym guessing
    assert check_answer("stocks", "Shares", target_language_code="en") is False
    # No partial translation acceptance
    assert check_answer("Balance", "Balance sheet", target_language_code="en") is False
    # No global article/preposition/punctuation stripping
    assert check_answer("Haus", "das Haus", target_language_code="de") is False
    assert check_answer("run", "to run", target_language_code="en") is False


def test_accepts_explicit_accepted_alternatives() -> None:
    assert check_answer("property", "Property", ["real estate"], target_language_code="en") is True
    assert check_answer("Real  Estate", "Property", ["real estate"], target_language_code="en") is True
    assert check_answer("house", "Property", ["real estate"], target_language_code="en") is False


def test_non_latin_and_turkish_case_rules() -> None:
    assert check_answer("مرحبا", "مرحبا", target_language_code="ar") is True
    assert check_answer("שלום", "שלום", target_language_code="he") is True
    assert check_answer("東京", "東京", target_language_code="ja") is True
    assert check_answer("Москва", "москва", target_language_code="ru") is True
    # Turkish dotted/dotless I
    assert check_answer("İSTANBUL", "istanbul", target_language_code="tr") is True
    assert check_answer("ISIK", "ısık", target_language_code="tr") is True
