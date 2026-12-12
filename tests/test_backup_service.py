"""Tests for verified SQLite backup creation, corrupt-file rejection, and atomic restore."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from novivoca.core.container import AppContainer


def test_backup_and_restore_full_roundtrip(
    app_container: AppContainer,
    sample_lesson_id: int,
    tmp_path: Path,
) -> None:
    # Make progress & change settings before taking backup
    app_container.settings_repo.set("ui_language", "en")
    app_container.learning_engine.submit_answer(sample_lesson_id, "Shares")

    backup_file = tmp_path / "novivoca_backup.db"
    app_container.backup_service.create_backup(backup_file)

    val = app_container.backup_service.validate_backup(backup_file)
    assert val.is_valid is True
    assert val.lesson_count == 1

    # Mutate live DB (delete lesson & change setting)
    app_container.lesson_service.delete_lesson(sample_lesson_id)
    app_container.settings_repo.set("ui_language", "pl")
    assert len(app_container.lesson_repo.list_summaries()) == 0

    # Restore backup and verify everything came back intact
    res = app_container.backup_service.restore_backup(backup_file)
    assert res.is_valid is True
    assert app_container.settings_repo.get("ui_language") == "en"
    restored = app_container.lesson_repo.get_summary(sample_lesson_id)
    assert restored is not None and restored.word_count == 20
    st = app_container.learning_engine.get_state(sample_lesson_id)
    assert st.lesson_correct_answers == 1


def test_invalid_backups_rejected_safely(app_container: AppContainer, tmp_path: Path) -> None:
    # 1. Plain text fake file
    fake = tmp_path / "not_a_db.db"
    fake.write_text("This is not SQLite!", encoding="utf-8")
    r1 = app_container.backup_service.validate_backup(fake)
    assert r1.is_valid is False
    assert r1.error_code in ("backup_corrupt", "backup_not_sqlite")

    # 2. Valid SQLite file missing NoviVoca tables
    other_db = tmp_path / "other.db"
    conn = sqlite3.connect(str(other_db))
    conn.execute("CREATE TABLE foo (id INTEGER PRIMARY KEY);")
    conn.commit()
    conn.close()
    r2 = app_container.backup_service.validate_backup(other_db)
    assert r2.is_valid is False
    assert r2.error_code == "backup_missing_tables"
