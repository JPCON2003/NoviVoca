"""Tests for strict CSV import, validation diagnostics, duplicate handling, and formula-safe export."""

from __future__ import annotations

from pathlib import Path

from novivoca.core.csv_service import (
    export_csv_file,
    parse_csv_content,
    parse_csv_file,
    sanitize_csv_cell,
    write_csv_template,
)


def test_import_valid_semicolon_and_comma_and_quotes() -> None:
    semi = (
        "no;native language;foreign language\n"
        "1;Akcje;Shares\n"
        '2;"Płynność; finansowa";"Liquidity, cash"\n'
    )
    res_s = parse_csv_content(semi)
    assert res_s.is_valid
    assert res_s.delimiter == ";"
    assert res_s.rows == [("Akcje", "Shares"), ("Płynność; finansowa", "Liquidity, cash")]

    comma = (
        "no,native language,foreign language\n"
        "1,Dom,House\n"
        '2,"A, B","C, D"\n'
    )
    res_c = parse_csv_content(comma)
    assert res_c.is_valid
    assert res_c.delimiter == ","
    assert res_c.rows == [("Dom", "House"), ("A, B", "C, D")]


def test_import_utf8_bom_diacritics_and_non_latin(tmp_path: Path) -> None:
    csv_file = tmp_path / "unicode_bom.csv"
    content = (
        "no;native language;foreign language\n"
        "1;Żółć;Bile\n"
        "2;Привіт;Hello\n"
        "3;مرحبا;Welcome\n"
        "4;שלום;Peace\n"
        "5;日本語;Japanese\n"
        "6;한국어;Korean\n"
    )
    csv_file.write_text(content, encoding="utf-8-sig")
    res = parse_csv_file(csv_file)
    assert res.is_valid
    assert len(res.rows) == 6
    assert res.rows[0] == ("Żółć", "Bile")
    assert res.rows[2] == ("مرحبا", "Welcome")
    assert res.rows[4] == ("日本語", "Japanese")


def test_rejects_invalid_headers_and_language_specific_headers() -> None:
    bad1 = "nr;polski;angielski\n1;Dom;House\n"
    r1 = parse_csv_content(bad1)
    assert not r1.is_valid
    assert r1.errors[0].code == "csv_invalid_headers"
    assert r1.errors[0].row_number == 1

    bad2 = "No;Native Language;Foreign Language\n1;Dom;House\n"
    r2 = parse_csv_content(bad2)
    assert not r2.is_valid
    assert r2.errors[0].code == "csv_invalid_headers"


def test_validates_columns_numbering_and_empty_cells_with_row_numbers() -> None:
    bad_cols = "no;native language;foreign language\n1;Dom;House\n2;Kot\n"
    r_col = parse_csv_content(bad_cols)
    assert r_col.has_structural_errors
    assert r_col.errors[0].code == "csv_invalid_column_count"
    assert r_col.errors[0].row_number == 3

    bad_num = "no;native language;foreign language\n1;Dom;House\n5;Kot;Cat\n"
    r_num = parse_csv_content(bad_num)
    assert r_num.has_structural_errors
    assert r_num.errors[0].code == "csv_invalid_numbering_sequence"
    assert r_num.errors[0].row_number == 3

    empty_cell = "no;native language;foreign language\n1;Dom;House\n2;Kot;\n"
    r_emp = parse_csv_content(empty_cell)
    assert r_emp.has_structural_errors
    assert r_emp.errors[0].code == "csv_empty_cell"
    assert r_emp.errors[0].row_number == 3
    assert r_emp.errors[0].params["column"] == "foreign language"


def test_enforces_100_word_limit_without_silent_truncation() -> None:
    lines = ["no;native language;foreign language"]
    for i in range(1, 102):
        lines.append(f"{i};Word{i};Trans{i}")
    res = parse_csv_content("\n".join(lines))
    assert res.has_structural_errors
    assert res.errors[0].code == "csv_too_many_words"
    assert res.rows == []  # Must NOT silently truncate to 100


def test_detects_duplicates_without_silent_deletion() -> None:
    content = (
        "no;native language;foreign language\n"
        "1;Akcje;Shares\n"
        "2;Aktywa;Assets\n"
        "3;akcje;shares\n"
    )
    res = parse_csv_content(content)
    assert not res.has_structural_errors
    assert not res.is_valid
    assert len(res.rows) == 3  # Preserved so UI lets user edit instead of silent delete
    assert len(res.duplicates) == 1
    assert res.duplicates[0].row_number == 4
    assert res.duplicates[0].first_row_number == 2


def test_formula_safe_csv_export_and_template(tmp_path: Path) -> None:
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+1+1").startswith("'")
    assert sanitize_csv_cell("-2+3").startswith("'")
    assert sanitize_csv_cell("@SUM(1,2)").startswith("'")
    assert sanitize_csv_cell("Normal text") == "Normal text"

    out = tmp_path / "export.csv"
    export_csv_file(out, [("Akcje", "Shares"), ("=HYPERLINK(\"x\")", "Formula")])
    raw = out.read_text(encoding="utf-8-sig")
    assert raw.splitlines()[0] == "no;native language;foreign language"
    assert "'=HYPERLINK" in raw

    tpl = tmp_path / "template.csv"
    write_csv_template(tpl)
    assert tpl.read_text(encoding="utf-8-sig").strip() == "no;native language;foreign language"
