"""Versioned SQLite schema migrations and initial reference data seeding."""

from __future__ import annotations

import sqlite3
from typing import Callable

from novivoca.config.constants import DEFAULT_SETTINGS
from novivoca.core.languages import PREDEFINED_LANGUAGES
from novivoca.database.connection import Database, utc_now_iso

LATEST_SCHEMA_VERSION = 2

REQUIRED_TABLES: frozenset[str] = frozenset(
    {
        "schema_version",
        "settings",
        "languages",
        "lessons",
        "vocabulary",
        "accepted_answers",
        "word_progress",
        "lesson_progress",
        "learning_sessions",
        "answer_history",
        "exams",
        "exam_questions",
        "exam_answers",
    }
)


def _migration_v1(conn: sqlite3.Connection) -> None:
    """Create initial NoviVoca v1.0.0 relational schema (all 13 logical tables)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL,
            description TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS languages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name_pl TEXT NOT NULL,
            name_en TEXT NOT NULL,
            is_custom INTEGER NOT NULL DEFAULT 0 CHECK (is_custom IN (0, 1)),
            is_rtl INTEGER NOT NULL DEFAULT 0 CHECK (is_rtl IN (0, 1)),
            collation_locale TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            header TEXT NOT NULL DEFAULT '',
            source_language_id INTEGER NOT NULL REFERENCES languages(id),
            target_language_id INTEGER NOT NULL REFERENCES languages(id),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_opened_at TEXT,
            CHECK (source_language_id != target_language_id)
        );

        CREATE TABLE IF NOT EXISTS vocabulary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT NOT NULL UNIQUE,
            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            sort_order INTEGER NOT NULL DEFAULT 0,
            native_text TEXT NOT NULL,
            foreign_text TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS accepted_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vocabulary_id INTEGER NOT NULL REFERENCES vocabulary(id) ON DELETE CASCADE,
            answer_text TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(vocabulary_id, answer_text)
        );

        CREATE TABLE IF NOT EXISTS word_progress (
            vocabulary_id INTEGER PRIMARY KEY REFERENCES vocabulary(id) ON DELETE CASCADE,
            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            consecutive_correct INTEGER NOT NULL DEFAULT 0 CHECK (consecutive_correct >= 0 AND consecutive_correct <= 5),
            is_mastered INTEGER NOT NULL DEFAULT 0 CHECK (is_mastered IN (0, 1)),
            total_correct INTEGER NOT NULL DEFAULT 0 CHECK (total_correct >= 0),
            total_wrong INTEGER NOT NULL DEFAULT 0 CHECK (total_wrong >= 0),
            mastered_at TEXT,
            last_answered_at TEXT
        );

        CREATE TABLE IF NOT EXISTS lesson_progress (
            lesson_id INTEGER PRIMARY KEY REFERENCES lessons(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'not_started'
                CHECK (status IN ('not_started', 'learning_in_progress', 'exam_in_progress', 'passed')),
            learning_completed INTEGER NOT NULL DEFAULT 0 CHECK (learning_completed IN (0, 1)),
            learning_completed_at TEXT,
            current_vocab_id INTEGER REFERENCES vocabulary(id) ON DELETE SET NULL,
            current_exam_streak INTEGER NOT NULL DEFAULT 0 CHECK (current_exam_streak >= 0),
            longest_exam_streak INTEGER NOT NULL DEFAULT 0 CHECK (longest_exam_streak >= 0),
            ever_passed INTEGER NOT NULL DEFAULT 0 CHECK (ever_passed IN (0, 1)),
            passed_at TEXT,
            last_exam_vocab_ids TEXT NOT NULL DEFAULT '[]',
            last_activity_at TEXT
        );

        CREATE TABLE IF NOT EXISTS learning_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            stage TEXT NOT NULL CHECK (stage IN ('learning', 'exam')),
            started_at TEXT NOT NULL,
            ended_at TEXT,
            active_seconds INTEGER NOT NULL DEFAULT 0 CHECK (active_seconds >= 0),
            study_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS answer_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            vocabulary_id INTEGER REFERENCES vocabulary(id) ON DELETE SET NULL,
            stage TEXT NOT NULL CHECK (stage IN ('learning', 'exam')),
            prompt_text TEXT NOT NULL,
            expected_text TEXT NOT NULL,
            user_answer TEXT NOT NULL,
            is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
            answered_at TEXT NOT NULL,
            answer_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            exam_number INTEGER NOT NULL CHECK (exam_number >= 1),
            status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'completed')),
            started_at TEXT NOT NULL,
            completed_at TEXT,
            exam_date TEXT NOT NULL,
            duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0),
            total_questions INTEGER NOT NULL DEFAULT 10 CHECK (total_questions >= 1),
            correct_count INTEGER NOT NULL DEFAULT 0 CHECK (correct_count >= 0),
            wrong_count INTEGER NOT NULL DEFAULT 0 CHECK (wrong_count >= 0),
            score_percent REAL NOT NULL DEFAULT 0.0,
            passed INTEGER NOT NULL DEFAULT 0 CHECK (passed IN (0, 1)),
            streak_after INTEGER NOT NULL DEFAULT 0 CHECK (streak_after >= 0)
        );

        CREATE TABLE IF NOT EXISTS exam_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            vocabulary_id INTEGER REFERENCES vocabulary(id) ON DELETE SET NULL,
            question_order INTEGER NOT NULL CHECK (question_order >= 1),
            prompt_text TEXT NOT NULL,
            expected_text TEXT NOT NULL,
            UNIQUE(exam_id, question_order)
        );

        CREATE TABLE IF NOT EXISTS exam_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            exam_question_id INTEGER NOT NULL UNIQUE REFERENCES exam_questions(id) ON DELETE CASCADE,
            user_answer TEXT NOT NULL DEFAULT '',
            is_correct INTEGER CHECK (is_correct IS NULL OR is_correct IN (0, 1)),
            updated_at TEXT NOT NULL
        );

        -- Performance indexes
        CREATE INDEX IF NOT EXISTS idx_lessons_src_lang ON lessons(source_language_id);
        CREATE INDEX IF NOT EXISTS idx_lessons_dst_lang ON lessons(target_language_id);
        CREATE INDEX IF NOT EXISTS idx_vocab_lesson ON vocabulary(lesson_id);
        CREATE INDEX IF NOT EXISTS idx_accepted_vocab ON accepted_answers(vocabulary_id);
        CREATE INDEX IF NOT EXISTS idx_wp_lesson_mastered ON word_progress(lesson_id, is_mastered);
        CREATE INDEX IF NOT EXISTS idx_sessions_lesson_date ON learning_sessions(lesson_id, study_date);
        CREATE INDEX IF NOT EXISTS idx_sessions_stage_date ON learning_sessions(stage, study_date);
        CREATE INDEX IF NOT EXISTS idx_history_lesson_date ON answer_history(lesson_id, answer_date);
        CREATE INDEX IF NOT EXISTS idx_history_vocab ON answer_history(vocabulary_id);
        CREATE INDEX IF NOT EXISTS idx_history_stage_date ON answer_history(stage, answer_date);
        CREATE INDEX IF NOT EXISTS idx_exams_lesson_status ON exams(lesson_id, status);
        CREATE INDEX IF NOT EXISTS idx_exams_date ON exams(exam_date);
        CREATE INDEX IF NOT EXISTS idx_exam_q_exam ON exam_questions(exam_id);
        CREATE INDEX IF NOT EXISTS idx_exam_a_exam ON exam_answers(exam_id);
        """
    )


def _migration_v2(conn: sqlite3.Connection) -> None:
    """Add practice_test_state table for persisting zero-overlap draws in Tests tab (v1.1.0)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS practice_test_state (
            mode_key TEXT PRIMARY KEY,
            last_vocab_ids TEXT NOT NULL DEFAULT '[]',
            updated_at TEXT NOT NULL
        );
        """
    )


MIGRATIONS: list[tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "Initial NoviVoca v1.0.0 schema", _migration_v1),
    (2, "Add practice_test_state table for Tests tab zero-overlap tracking", _migration_v2),
]


def _seed_reference_data(db: Database) -> None:
    """Ensure all 40 predefined languages and default settings exist without overwriting user data."""
    now = utc_now_iso()
    with db.transaction() as conn:
        for lang in PREDEFINED_LANGUAGES:
            conn.execute(
                """
                INSERT INTO languages (code, name_pl, name_en, is_custom, is_rtl, collation_locale)
                VALUES (?, ?, ?, 0, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    name_pl = excluded.name_pl,
                    name_en = excluded.name_en,
                    is_rtl = excluded.is_rtl,
                    collation_locale = excluded.collation_locale
                WHERE languages.is_custom = 0
                """,
                (lang.code, lang.name_pl, lang.name_en, int(lang.is_rtl), lang.collation_locale),
            )
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, now),
            )


def run_migrations(db: Database) -> int:
    """Apply any pending schema migrations and seed reference data.

    Returns the resulting schema version.
    """
    conn = db.connection
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL,
            description TEXT NOT NULL
        );
        """
    )
    row = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_version;").fetchone()
    current_version = int(row["v"]) if row else 0

    for version, description, fn in MIGRATIONS:
        if version > current_version:
            fn(conn)
            conn.execute(
                "INSERT INTO schema_version (version, applied_at, description) VALUES (?, ?, ?);",
                (version, utc_now_iso(), description),
            )
            current_version = version

    _seed_reference_data(db)
    return current_version
