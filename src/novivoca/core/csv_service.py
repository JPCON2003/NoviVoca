"""Strict CSV import, export (with spreadsheet formula safety), and template generation."""

from __future__ import annotations

import csv
import io
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from novivoca.config.constants import CSV_HEADERS, MAX_WORDS_PER_LESSON

# OWASP spreadsheet formula injection triggers
_FORMULA_TRIGGER_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True)
class CsvIssue:
    code: str
    row_number: int | None = None
    params: dict[str, str | int] = field(default_factory=dict)


@dataclass(frozen=True)
class DuplicatePair:
    row_number: int
    first_row_number: int
    native_text: str
    foreign_text: str


@dataclass
class CsvImportResult:
    rows: list[tuple[str, str]] = field(default_factory=list)
    errors: list[CsvIssue] = field(default_factory=list)
    duplicates: list[DuplicatePair] = field(default_factory=list)
    delimiter: str = ";"

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0 and len(self.duplicates) == 0

    @property
    def has_structural_errors(self) -> bool:
        return len(self.errors) > 0


def _detect_delimiter(first_non_empty_line: str) -> str | None:
    """Detect whether the CSV header uses semicolon or comma delimiter."""
    for delim in (";", ","):
        parsed = next(csv.reader([first_non_empty_line], delimiter=delim), [])
        if [c.strip() for c in parsed] == list(CSV_HEADERS):
            return delim

    # If headers are invalid, still pick the likeliest delimiter to give accurate column diagnostics
    semi_count = first_non_empty_line.count(";")
    comma_count = first_non_empty_line.count(",")
    if semi_count > 0 and semi_count >= comma_count:
        return ";"
    if comma_count > 0:
        return ","
    return None


def _normalize_cell(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).strip().split())


def find_duplicates(rows: Sequence[tuple[str, str]]) -> list[DuplicatePair]:
    """Detect identical (native, foreign) pairs (case- and whitespace-normalized, preserving diacritics)."""
    seen: dict[tuple[str, str], int] = {}
    dups: list[DuplicatePair] = []
    for idx, (native, foreign) in enumerate(rows, start=1):
        key = (
            unicodedata.normalize("NFC", " ".join(native.strip().split())).casefold(),
            unicodedata.normalize("NFC", " ".join(foreign.strip().split())).casefold(),
        )
        if not key[0] and not key[1]:
            continue
        if key in seen:
            dups.append(
                DuplicatePair(
                    row_number=idx,
                    first_row_number=seen[key],
                    native_text=native,
                    foreign_text=foreign,
                )
            )
        else:
            seen[key] = idx
    return dups


def parse_csv_content(content: str) -> CsvImportResult:
    """Parse and strictly validate CSV content according to NoviVoca Section 13."""
    result = CsvImportResult()

    # Strip UTF-8 BOM if passed directly in string
    if content.startswith("\ufeff"):
        content = content[1:]

    if not content.strip():
        result.errors.append(CsvIssue(code="csv_empty_file"))
        return result

    lines = content.splitlines()
    first_line_idx = None
    for i, ln in enumerate(lines):
        if ln.strip():
            first_line_idx = i
            break
    if first_line_idx is None:
        result.errors.append(CsvIssue(code="csv_empty_file"))
        return result

    header_line = lines[first_line_idx]
    delimiter = _detect_delimiter(header_line)
    if delimiter is None:
        result.errors.append(
            CsvIssue(
                code="csv_invalid_headers",
                row_number=first_line_idx + 1,
                params={"expected": ";".join(CSV_HEADERS)},
            )
        )
        return result
    result.delimiter = delimiter

    # Parse full CSV with Python's csv.reader to properly handle quoted multi-character fields
    reader = csv.reader(io.StringIO(content), delimiter=delimiter, quotechar='"')
    raw_rows = list(reader)

    # Locate header row (skip any leading blank lines)
    header_pos = 0
    while header_pos < len(raw_rows) and not any(cell.strip() for cell in raw_rows[header_pos]):
        header_pos += 1
    if header_pos >= len(raw_rows):
        result.errors.append(CsvIssue(code="csv_empty_file"))
        return result

    header_cells = [c.strip() for c in raw_rows[header_pos]]
    if len(header_cells) != 3:
        result.errors.append(
            CsvIssue(
                code="csv_invalid_column_count",
                row_number=header_pos + 1,
                params={"found": len(header_cells), "expected": 3},
            )
        )
        return result

    if tuple(header_cells) != CSV_HEADERS:
        result.errors.append(
            CsvIssue(
                code="csv_invalid_headers",
                row_number=header_pos + 1,
                params={"expected": ";".join(CSV_HEADERS), "found": delimiter.join(header_cells)},
            )
        )
        return result

    # Validate data rows
    parsed_words: list[tuple[str, str]] = []
    expected_no = 1
    seen_numbers: set[int] = set()

    for file_row_idx in range(header_pos + 1, len(raw_rows)):
        row = raw_rows[file_row_idx]
        line_num = file_row_idx + 1

        # Skip completely empty trailing/blank lines
        if not row or all(not c.strip() for c in row):
            continue

        if len(row) != 3:
            result.errors.append(
                CsvIssue(
                    code="csv_invalid_column_count",
                    row_number=line_num,
                    params={"found": len(row), "expected": 3},
                )
            )
            continue

        no_raw, native_raw, foreign_raw = row[0].strip(), _normalize_cell(row[1]), _normalize_cell(row[2])

        if not no_raw:
            result.errors.append(
                CsvIssue(code="csv_empty_cell", row_number=line_num, params={"column": "no"})
            )
            continue

        if not no_raw.isdigit() or int(no_raw) <= 0:
            result.errors.append(
                CsvIssue(
                    code="csv_invalid_number",
                    row_number=line_num,
                    params={"value": no_raw, "expected": expected_no},
                )
            )
            continue

        num_val = int(no_raw)
        if num_val in seen_numbers or num_val != expected_no:
            result.errors.append(
                CsvIssue(
                    code="csv_invalid_numbering_sequence",
                    row_number=line_num,
                    params={"value": num_val, "expected": expected_no},
                )
            )
            continue

        seen_numbers.add(num_val)
        expected_no += 1

        if not native_raw:
            result.errors.append(
                CsvIssue(
                    code="csv_empty_cell",
                    row_number=line_num,
                    params={"column": "native language"},
                )
            )
            continue

        if not foreign_raw:
            result.errors.append(
                CsvIssue(
                    code="csv_empty_cell",
                    row_number=line_num,
                    params={"column": "foreign language"},
                )
            )
            continue

        parsed_words.append((native_raw, foreign_raw))

    if not parsed_words and not result.errors:
        result.errors.append(CsvIssue(code="csv_no_data_rows"))
        return result

    if len(parsed_words) > MAX_WORDS_PER_LESSON:
        # Never silently truncate files with more than 100 words!
        result.errors.append(
            CsvIssue(
                code="csv_too_many_words",
                row_number=header_pos + 1 + MAX_WORDS_PER_LESSON + 1,
                params={"count": len(parsed_words), "max": MAX_WORDS_PER_LESSON},
            )
        )
        return result

    if not result.errors:
        result.rows = parsed_words
        # Detect identical duplicates without silently deleting them (Section 13)
        raw_dups = find_duplicates(parsed_words)
        # Convert 1-based data row index to actual CSV line number (header_pos + 1 + idx)
        result.duplicates = [
            DuplicatePair(
                row_number=header_pos + 1 + d.row_number,
                first_row_number=header_pos + 1 + d.first_row_number,
                native_text=d.native_text,
                foreign_text=d.foreign_text,
            )
            for d in raw_dups
        ]

    return result


def parse_csv_file(path: Path) -> CsvImportResult:
    """Read a UTF-8 or UTF-8-BOM CSV file safely and validate its contents."""
    result = CsvImportResult()
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        result.errors.append(CsvIssue(code="csv_file_not_found"))
        return result

    # Basic safety limit (5 MB is orders of magnitude above any 100-word CSV)
    if file_path.stat().st_size > 5 * 1024 * 1024:
        result.errors.append(CsvIssue(code="csv_file_too_large"))
        return result

    try:
        content = file_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        result.errors.append(CsvIssue(code="csv_invalid_encoding"))
        return result
    except OSError as exc:
        result.errors.append(CsvIssue(code="csv_read_error", params={"detail": str(exc)}))
        return result

    return parse_csv_content(content)


def sanitize_csv_cell(value: str) -> str:
    """Neutralize spreadsheet formula injection payloads on CSV export (Section 25)."""
    if not value:
        return ""
    # Strip leading whitespace only to inspect potential formula prefix
    stripped = value.lstrip(" ")
    if stripped and stripped[0] in _FORMULA_TRIGGER_PREFIXES:
        return "'" + value
    return value


def export_csv_file(
    path: Path,
    words: Iterable[tuple[str, str]],
    delimiter: str = ";",
    include_bom: bool = True,
) -> Path:
    """Export vocabulary pairs to a strict, formula-safe NoviVoca CSV file."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    encoding = "utf-8-sig" if include_bom else "utf-8"

    with out_path.open("w", encoding=encoding, newline="") as fh:
        writer = csv.writer(fh, delimiter=delimiter, quotechar='"', quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(CSV_HEADERS))
        for idx, (native_text, foreign_text) in enumerate(words, start=1):
            writer.writerow(
                [
                    str(idx),
                    sanitize_csv_cell(native_text),
                    sanitize_csv_cell(foreign_text),
                ]
            )
    return out_path


def write_csv_template(path: Path) -> Path:
    """Write a clean NoviVoca CSV template with exact headers and two illustrative empty-ready rows."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";", quotechar='"', quoting=csv.QUOTE_MINIMAL)
        writer.writerow(list(CSV_HEADERS))
    return out_path
