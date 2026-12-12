"""Shared pytest fixtures for NoviVoca automated tests."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import pytest

# Run Qt tests cleanly without requiring a physical monitor in CI
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from novivoca.core.container import AppContainer


SAMPLE_20_WORDS: list[tuple[str, str]] = [
    ("Żaba", "Frog"),
    ("Akcje", "Shares"),
    ("Aktywa", "Assets"),
    ("Bilans", "Balance sheet"),
    ("Budżet", "Budget"),
    ("Ćma", "Moth"),
    ("Dywidenda", "Dividend"),
    ("Inflacja", "Inflation"),
    ("Inwestycja", "Investment"),
    ("Kapitał", "Capital"),
    ("Kredyt", "Loan"),
    ("Łąka", "Meadow"),
    ("Las", "Forest"),
    ("Nieruchomość", "Property"),
    ("Obligacja", "Bond"),
    ("Odsetki", "Interest"),
    ("Pasywa", "Liabilities"),
    ("Przychód", "Revenue"),
    ("Ślimak", "Snail"),
    ("Zysk", "Profit"),
]


@pytest.fixture()
def app_container(tmp_path: Path) -> Iterator[AppContainer]:
    db_path = tmp_path / "test_novivoca.db"
    container = AppContainer(db_path)
    try:
        yield container
    finally:
        container.close()


@pytest.fixture()
def sample_lesson_id(app_container: AppContainer) -> int:
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    assert pl is not None and en is not None
    summary = app_container.lesson_service.create_lesson(
        name="Finanse i Natura",
        header="Słownictwo",
        source_language_id=pl.id,
        target_language_id=en.id,
        words=SAMPLE_20_WORDS,
    )
    return summary.id
