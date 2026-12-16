"""Tests for SQLite schema, 13 required tables, WAL, migrations, and upgrade data preservation."""

from __future__ import annotations

from pathlib import Path

from novivoca.config.constants import DEFAULT_SETTINGS
from novivoca.core.container import AppContainer
from novivoca.database.migrations import LATEST_SCHEMA_VERSION, REQUIRED_TABLES, run_migrations


def test_all_required_tables_and_pragmas(app_container: AppContainer) -> None:
    rows = app_container.db.fetchall(
        "SELECT name FROM sqlite_master WHERE type = 'table';"
    )
    tables = {str(r["name"]) for r in rows}
    assert REQUIRED_TABLES.issubset(tables)

    fk = app_container.db.fetchone("PRAGMA foreign_keys;")
    assert fk is not None and int(fk[0]) == 1

    jm = app_container.db.fetchone("PRAGMA journal_mode;")
    assert jm is not None and str(jm[0]).lower() == "wal"

    assert app_container.schema_version == LATEST_SCHEMA_VERSION


def test_predefined_languages_and_default_settings_seeded(app_container: AppContainer) -> None:
    langs = app_container.language_repo.list_predefined()
    assert len(langs) == 40
    settings = app_container.settings_repo.get_all()
    for k, v in DEFAULT_SETTINGS.items():
        assert settings[k] == v


def test_remigration_preserves_existing_user_data(tmp_path: Path) -> None:
    db_path = tmp_path / "upgrade_test.db"
    c1 = AppContainer(db_path)
    c1.settings_repo.set("ui_language", "en")
    c1.settings_repo.set("theme", "dark")
    pl = c1.language_repo.get_by_code("pl")
    en = c1.language_repo.get_by_code("en")
    assert pl and en
    ls = c1.lesson_service.create_lesson("Persisted", "Header", pl.id, en.id, [("Kot", "Cat")])
    c1.close()

    # Re-open and re-run migrations (simulates application update)
    c2 = AppContainer(db_path)
    assert run_migrations(c2.db) == LATEST_SCHEMA_VERSION
    assert c2.settings_repo.get("ui_language") == "en"
    assert c2.settings_repo.get("theme") == "dark"
    assert c2.settings_repo.get("auto_check_updates") == "true"
    loaded = c2.lesson_repo.get_summary(ls.id)
    assert loaded is not None and loaded.name == "Persisted"
    row = c2.db.fetchone(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='practice_test_state';"
    )
    assert row is not None
    c2.close()
