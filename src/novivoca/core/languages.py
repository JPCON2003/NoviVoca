"""Predefined 40 languages with Polish/English names, collation locales, and RTL flags."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PredefinedLanguageSpec:
    code: str
    name_pl: str
    name_en: str
    collation_locale: str
    is_rtl: bool = False


# Exact 40 predefined languages specified in NoviVoca v1.0.0 Master Prompt (Section 15)
PREDEFINED_LANGUAGES: tuple[PredefinedLanguageSpec, ...] = (
    PredefinedLanguageSpec("sq", "Albański", "Albanian", "sq_AL"),
    PredefinedLanguageSpec("en", "Angielski", "English", "en_US"),
    PredefinedLanguageSpec("ar", "Arabski", "Arabic", "ar_SA", is_rtl=True),
    PredefinedLanguageSpec("be", "Białoruski", "Belarusian", "be_BY"),
    PredefinedLanguageSpec("bg", "Bułgarski", "Bulgarian", "bg_BG"),
    PredefinedLanguageSpec("zh-Hant", "Chiński tradycyjny", "Chinese (Traditional)", "zh_TW"),
    PredefinedLanguageSpec("zh-Hans", "Chiński uproszczony", "Chinese (Simplified)", "zh_CN"),
    PredefinedLanguageSpec("hr", "Chorwacki", "Croatian", "hr_HR"),
    PredefinedLanguageSpec("cs", "Czeski", "Czech", "cs_CZ"),
    PredefinedLanguageSpec("da", "Duński", "Danish", "da_DK"),
    PredefinedLanguageSpec("et", "Estoński", "Estonian", "et_EE"),
    PredefinedLanguageSpec("fi", "Fiński", "Finnish", "fi_FI"),
    PredefinedLanguageSpec("fr", "Francuski", "French", "fr_FR"),
    PredefinedLanguageSpec("el", "Grecki", "Greek", "el_GR"),
    PredefinedLanguageSpec("he", "Hebrajski", "Hebrew", "he_IL", is_rtl=True),
    PredefinedLanguageSpec("hi", "Hindi", "Hindi", "hi_IN"),
    PredefinedLanguageSpec("es", "Hiszpański", "Spanish", "es_ES"),
    PredefinedLanguageSpec("id", "Indonezyjski", "Indonesian", "id_ID"),
    PredefinedLanguageSpec("is", "Islandzki", "Icelandic", "is_IS"),
    PredefinedLanguageSpec("ja", "Japoński", "Japanese", "ja_JP"),
    PredefinedLanguageSpec("ca", "Kataloński", "Catalan", "ca_ES"),
    PredefinedLanguageSpec("ko", "Koreański", "Korean", "ko_KR"),
    PredefinedLanguageSpec("lt", "Litewski", "Lithuanian", "lt_LT"),
    PredefinedLanguageSpec("la", "Łacina", "Latin", "la_VA"),
    PredefinedLanguageSpec("lv", "Łotewski", "Latvian", "lv_LV"),
    PredefinedLanguageSpec("nl", "Niderlandzki", "Dutch", "nl_NL"),
    PredefinedLanguageSpec("de", "Niemiecki", "German", "de_DE"),
    PredefinedLanguageSpec("no", "Norweski", "Norwegian", "nb_NO"),
    PredefinedLanguageSpec("pl", "Polski", "Polish", "pl_PL"),
    PredefinedLanguageSpec("pt", "Portugalski", "Portuguese", "pt_PT"),
    PredefinedLanguageSpec("ru", "Rosyjski", "Russian", "ru_RU"),
    PredefinedLanguageSpec("ro", "Rumuński", "Romanian", "ro_RO"),
    PredefinedLanguageSpec("sr", "Serbski", "Serbian", "sr_RS"),
    PredefinedLanguageSpec("sk", "Słowacki", "Slovak", "sk_SK"),
    PredefinedLanguageSpec("sl", "Słoweński", "Slovenian", "sl_SI"),
    PredefinedLanguageSpec("sv", "Szwedzki", "Swedish", "sv_SE"),
    PredefinedLanguageSpec("th", "Tajski", "Thai", "th_TH"),
    PredefinedLanguageSpec("tr", "Turecki", "Turkish", "tr_TR"),
    PredefinedLanguageSpec("uk", "Ukraiński", "Ukrainian", "uk_UA"),
    PredefinedLanguageSpec("it", "Włoski", "Italian", "it_IT"),
)

PREDEFINED_BY_CODE: dict[str, PredefinedLanguageSpec] = {
    lang.code: lang for lang in PREDEFINED_LANGUAGES
}

# Languages where scripts are unicameral (no uppercase/lowercase distinction);
# casefolding is still safe on Latin/Cyrillic/Greek/etc., and neutral on unicameral scripts.
TURKIC_CASE_CODES = frozenset({"tr"})


def detect_rtl_text(text: str) -> bool:
    """Detect if text contains strongly RTL characters (Arabic, Hebrew, Syriac, Thaana)."""
    for ch in text:
        cp = ord(ch)
        if (
            0x0590 <= cp <= 0x05FF  # Hebrew
            or 0x0600 <= cp <= 0x06FF  # Arabic
            or 0x0750 <= cp <= 0x077F  # Arabic Supplement
            or 0x08A0 <= cp <= 0x08FF  # Arabic Extended-A
            or 0xFB50 <= cp <= 0xFDFF  # Arabic Presentation Forms-A
            or 0xFE70 <= cp <= 0xFEFF  # Arabic Presentation Forms-B
        ):
            return True
    return False
