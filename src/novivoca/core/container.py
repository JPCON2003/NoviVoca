"""Dependency container wiring database, repositories, and core services."""

from __future__ import annotations

from pathlib import Path

from novivoca.config.paths import get_database_path
from novivoca.core.backup_service import BackupService
from novivoca.core.exam_engine import ExamEngine
from novivoca.core.learning_engine import LearningEngine
from novivoca.core.lesson_service import LessonService
from novivoca.core.practice_test_engine import PracticeTestEngine
from novivoca.core.sound_service import SoundService
from novivoca.core.stats_service import StatsService
from novivoca.core.update_service import UpdateService
from novivoca.database.connection import Database
from novivoca.database.migrations import run_migrations
from novivoca.database.repositories import (
    LanguageRepository,
    LessonRepository,
    SettingsRepository,
)


class AppContainer:
    """Owns the SQLite database lifecycle and exposes all core services."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_database_path()
        self.db = Database(self.db_path)
        self.schema_version = run_migrations(self.db)

        self.settings_repo = SettingsRepository(self.db)
        self.language_repo = LanguageRepository(self.db)
        self.lesson_repo = LessonRepository(self.db)

        self.lesson_service = LessonService(self.db, self.lesson_repo, self.language_repo)
        self.learning_engine = LearningEngine(self.db, self.lesson_repo)
        self.exam_engine = ExamEngine(self.db, self.lesson_repo)
        self.practice_test_engine = PracticeTestEngine(self.db, self.lesson_repo)
        self.stats_service = StatsService(self.db, self.lesson_repo, self.settings_repo)
        self.backup_service = BackupService(self.db)
        self.update_service = UpdateService(self.backup_service)
        self.sound_service = SoundService(self.settings_repo)

    def close(self) -> None:
        self.db.close()
