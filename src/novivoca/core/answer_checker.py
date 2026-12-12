"""Local, deterministic answer validation without AI or fuzzy heuristics."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

from novivoca.core.languages import TURKIC_CASE_CODES

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_answer(text: str, language_code: str = "") -> str:
    """Normalize an answer strictly per NoviVoca specification (Section 19).

    Rules applied:
    - Unicode NFC normalization (preserves all diacritics and combining characters consistently)
    - Trim leading and trailing whitespace
    - Collapse multiple internal whitespace characters into a single space
    - Case-insensitive comparison where applicable (with Turkish I/ı and İ/i awareness)

    Rules intentionally NOT applied:
    - Does NOT strip diacritics (e.g. 'ż' != 'z', 'ü' != 'u', 'é' != 'e')
    - Does NOT strip articles, prepositions, or punctuation
    - Does NOT accept typos, partial matches, or unconfigured synonyms
    """
    if not text:
        return ""
    nfc = unicodedata.normalize("NFC", text)
    collapsed = _WHITESPACE_RE.sub(" ", nfc.strip())
    if not collapsed:
        return ""

    if language_code in TURKIC_CASE_CODES:
        # Handle Turkish dotted/dotless I before lowercasing
        collapsed = collapsed.replace("I", "ı").replace("İ", "i")
        return collapsed.lower()

    # Standard Unicode casefold preserves diacritics while handling case across
    # Latin, Cyrillic, Greek, etc., and leaves unicameral scripts (Arabic, Hebrew,
    # CJK, Hindi, Thai, Korean) untouched.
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
