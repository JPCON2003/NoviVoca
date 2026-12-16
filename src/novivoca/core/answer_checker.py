"""Local, deterministic answer validation without AI or fuzzy heuristics.

Updated in v1.1.0:
- Completely case-insensitive (Caps Lock or arbitrary mixed casing accepted)
- Ignores punctuation marks (., !, ?, :, ;, quotes, apostrophes, hyphens, brackets, etc.)
- Strictly preserves letters, digits, diacritics (ą, ć, ę, ł, ń, ó, ś, ź, ż, ü, é, ...),
  and rejects typos or missing/partial words.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

from novivoca.core.languages import TURKIC_CASE_CODES

_WHITESPACE_RE = re.compile(r"\s+")
# Apostrophe-like characters removed without inserting a space (so "don't" == "dont")
_APOSTROPHES = frozenset({"'", "\u2019", "\u2018", "\u02BC", "`"})


def _strip_punctuation(text: str) -> str:
    """Remove punctuation while keeping letters, combining marks, numbers, and word boundaries."""
    out: list[str] = []
    for ch in text:
        if ch in _APOSTROPHES:
            continue
        cat = unicodedata.category(ch)
        if cat.startswith("P"):
            # Replace punctuation (periods, commas, dashes, quotes, slashes, etc.) with space
            # so "Hello,world" and "well-known" match cleanly after whitespace collapsing.
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def normalize_answer(text: str, language_code: str = "") -> str:
    """Normalize an answer locally for NoviVoca v1.1.0 comparison.

    Rules applied:
    - Unicode NFC normalization (preserves all diacritics consistently)
    - Ignore punctuation marks (periods, commas, exclamation/question marks, apostrophes, etc.)
    - Trim leading/trailing whitespace and collapse multiple internal spaces
    - Case-insensitive comparison across all cased scripts (with Turkish İ/i and I/ı awareness)

    Rules intentionally NOT applied:
    - Does NOT strip diacritics (e.g. 'ż' != 'z', 'ü' != 'u', 'é' != 'e')
    - Does NOT accept typos, partial matches, or unconfigured synonyms
    - Does NOT strip articles or prepositions
    """
    if not text:
        return ""
    nfc = unicodedata.normalize("NFC", text)
    no_punct = _strip_punctuation(nfc)
    collapsed = _WHITESPACE_RE.sub(" ", no_punct.strip())

    # Fallback if text consisted purely of punctuation
    if not collapsed:
        collapsed = _WHITESPACE_RE.sub(" ", nfc.strip())
    if not collapsed:
        return ""

    if language_code in TURKIC_CASE_CODES:
        collapsed = collapsed.replace("I", "ı").replace("İ", "i")
        return collapsed.lower()

    return collapsed.casefold()


def check_answer(
    user_answer: str,
    primary_expected: str,
    accepted_alternatives: Iterable[str] = (),
    target_language_code: str = "",
) -> bool:
    """Return True iff the user's answer matches the primary translation or a saved alternative."""
    norm_user = normalize_answer(user_answer, target_language_code)
    if not norm_user:
        return False

    candidates = [primary_expected, *accepted_alternatives]
    for candidate in candidates:
        norm_expected = normalize_answer(candidate, target_language_code)
        if norm_expected and norm_user == norm_expected:
            return True
    return False
