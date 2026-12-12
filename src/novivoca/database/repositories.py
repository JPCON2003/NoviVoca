"""Data access repositories for settings, languages, lessons, vocabulary, and progress."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from typing import Optional

from novivoca.config.constants import DEFAULT_SETTINGS, STATUS_NOT_STARTED
from novivoca.core.languages import detect_rtl_text
from novivoca.database.connection import Database, utc_now_iso
from novivoca.models.domain import (
    AcceptedAnswer,
    Language,
    LessonSummary,
    VocabularyItem,
)


def _row_to_language(row: sqlite3.Row, prefix: str = "") -> Language:
    return Language(
        id=int(row[f"{prefix}id"]),
        code=str(row[f"{prefix}code"]),
        name_pl=str(row[f"{prefix}name_pl"]),
        name_en=str(row[f"{prefix}name_en"]),
        is_custom=bool(row[f"{prefix}is_custom"]),
        is_rtl=bool(row[f"{prefix}is_rtl"]),
        collation_locale=str(row[f"{prefix}collation_locale"]),
    )


class SettingsRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, key: str, default: str | None = None) -> str:
        row = self.db.fetchone("SELECT value FROM settings WHERE key = ?;", (key,))
        if row is not None:
            return str(row["value"])
        if default is not None:
            return default
        return DEFAULT_SETTINGS.get(key, "")

    def get_bool(self, key: str, default: bool = False) -> bool:
        val = self.get(key, "true" if default else "false").strip().lower()
        return val in ("1", "true", "yes", "on")

    def set(self, key: str, value: str) -> None:
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
                """,
                (key, str(value), now),
            )

    def get_all(self) -> dict[str, str]:
        rows = self.db.fetchall("SELECT key, value FROM settings;")
        result = dict(DEFAULT_SETTINGS)
        for row in rows:
            result[str(row["key"])] = str(row["value"])
        return result


class LanguageRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_predefined(self) -> list[Language]:
        rows = self.db.fetchall("SELECT * FROM languages WHERE is_custom = 0 ORDER BY id ASC;")
        return [_row_to_language(r) for r in rows]

    def list_all(self) -> list[Language]:
        rows = self.db.fetchall("SELECT * FROM languages ORDER BY is_custom ASC, name_pl ASC;")
        return [_row_to_language(r) for r in rows]

    def list_used_source_languages(self) -> list[Language]:
        rows = self.db.fetchall(
            """
            SELECT DISTINCT l.* FROM languages l
            INNER JOIN lessons ls ON ls.source_language_id = l.id
            ORDER BY l.name_pl ASC;
            """
        )
        return [_row_to_language(r) for r in rows]

    def list_used_target_languages(self) -> list[Language]:
        rows = self.db.fetchall(
            """
            SELECT DISTINCT l.* FROM languages l
            INNER JOIN lessons ls ON ls.target_language_id = l.id
            ORDER BY l.name_pl ASC;
            """
        )
        return [_row_to_language(r) for r in rows]

    def get_by_id(self, lang_id: int) -> Optional[Language]:
        row = self.db.fetchone("SELECT * FROM languages WHERE id = ?;", (lang_id,))
        return _row_to_language(row) if row else None

    def get_by_code(self, code: str) -> Optional[Language]:
        row = self.db.fetchone("SELECT * FROM languages WHERE code = ?;", (code,))
        return _row_to_language(row) if row else None

    def get_or_create_custom(self, custom_name: str) -> Language:
        clean = " ".join(custom_name.strip().split())
        if not clean:
            raise ValueError("Custom language name cannot be empty.")

        # Check existing case-insensitively (both predefined and custom)
        existing = self.db.fetchone(
            """
            SELECT * FROM languages
            WHERE LOWER(name_pl) = LOWER(?) OR LOWER(name_en) = LOWER(?)
            LIMIT 1;
            """,
            (clean, clean),
        )
        if existing:
            return _row_to_language(existing)

        slug = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-")
        if not slug:
            slug = uuid.uuid4().hex[:8]
        code = f"custom-{slug}"
        suffix = 1
        while self.get_by_code(code) is not None:
            suffix += 1
            code = f"custom-{slug}-{suffix}"

        is_rtl = 1 if detect_rtl_text(clean) else 0
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO languages (code, name_pl, name_en, is_custom, is_rtl, collation_locale)
                VALUES (?, ?, ?, 1, ?, '');
                """,
                (code, clean, clean, is_rtl),
            )
            new_id = int(cur.lastrowid)
        lang = self.get_by_id(new_id)
        assert lang is not None
        return lang


class LessonRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    _LESSON_SUMMARY_SELECT = """
        SELECT
            ls.id,
            ls.uid,
            ls.name,
            ls.header,
            ls.created_at,
            ls.updated_at,
            ls.last_opened_at,
            src.id AS src_id,
            src.code AS src_code,
            src.name_pl AS src_name_pl,
            src.name_en AS src_name_en,
            src.is_custom AS src_is_custom,
            src.is_rtl AS src_is_rtl,
            src.collation_locale AS src_collation_locale,
            dst.id AS dst_id,
            dst.code AS dst_code,
            dst.name_pl AS dst_name_pl,
            dst.name_en AS dst_name_en,
            dst.is_custom AS dst_is_custom,
            dst.is_rtl AS dst_is_rtl,
            dst.collation_locale AS dst_collation_locale,
            lp.status,
            lp.learning_completed,
            lp.current_exam_streak,
            lp.longest_exam_streak,
            lp.ever_passed,
            lp.passed_at,
            lp.last_activity_at,
            (SELECT COUNT(*) FROM vocabulary v WHERE v.lesson_id = ls.id) AS word_count,
            (SELECT COUNT(*) FROM word_progress wp WHERE wp.lesson_id = ls.id AND wp.is_mastered = 1) AS mastered_count,
            EXISTS(SELECT 1 FROM exams e WHERE e.lesson_id = ls.id AND e.status = 'in_progress') AS has_in_progress_exam
        FROM lessons ls
        INNER JOIN languages src ON src.id = ls.source_language_id
        INNER JOIN languages dst ON dst.id = ls.target_language_id
        INNER JOIN lesson_progress lp ON lp.lesson_id = ls.id
    """

    @staticmethod
    def _row_to_summary(row: sqlite3.Row) -> LessonSummary:
        return LessonSummary(
            id=int(row["id"]),
            uid=str(row["uid"]),
            name=str(row["name"]),
            header=str(row["header"]),
            source_language=_row_to_language(row, "src_"),
            target_language=_row_to_language(row, "dst_"),
            word_count=int(row["word_count"]),
            mastered_count=int(row["mastered_count"]),
            status=str(row["status"]),
            learning_completed=bool(row["learning_completed"]),
            current_exam_streak=int(row["current_exam_streak"]),
            longest_exam_streak=int(row["longest_exam_streak"]),
            ever_passed=bool(row["ever_passed"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            last_opened_at=row["last_opened_at"],
            last_activity_at=row["last_activity_at"],
            passed_at=row["passed_at"],
            has_in_progress_exam=bool(row["has_in_progress_exam"]),
        )

    def get_summary(self, lesson_id: int) -> Optional[LessonSummary]:
        row = self.db.fetchone(f"{self._LESSON_SUMMARY_SELECT} WHERE ls.id = ?;", (lesson_id,))
        return self._row_to_summary(row) if row else None

    def list_summaries(self) -> list[LessonSummary]:
        rows = self.db.fetchall(f"{self._LESSON_SUMMARY_SELECT} ORDER BY ls.created_at DESC, ls.id DESC;")
        return [self._row_to_summary(r) for r in rows]

    def get_vocabulary(self, lesson_id: int) -> list[VocabularyItem]:
        rows = self.db.fetchall(
            """
            SELECT
                v.id, v.uid, v.lesson_id, v.sort_order, v.native_text, v.foreign_text,
                v.created_at, v.updated_at,
                COALESCE(wp.consecutive_correct, 0) AS consecutive_correct,
                COALESCE(wp.is_mastered, 0) AS is_mastered,
                COALESCE(wp.total_correct, 0) AS total_correct,
                COALESCE(wp.total_wrong, 0) AS total_wrong,
                wp.mastered_at,
                wp.last_answered_at
            FROM vocabulary v
            LEFT JOIN word_progress wp ON wp.vocabulary_id = v.id
            WHERE v.lesson_id = ?
            ORDER BY v.sort_order ASC, v.id ASC;
            """,
            (lesson_id,),
        )
        accepted_rows = self.db.fetchall(
            """
            SELECT aa.id, aa.vocabulary_id, aa.answer_text, aa.created_at
            FROM accepted_answers aa
            INNER JOIN vocabulary v ON v.id = aa.vocabulary_id
            WHERE v.lesson_id = ?
            ORDER BY aa.id ASC;
            """,
            (lesson_id,),
        )
        by_vocab: dict[int, list[AcceptedAnswer]] = {}
        for ar in accepted_rows:
            vid = int(ar["vocabulary_id"])
            by_vocab.setdefault(vid, []).append(
                AcceptedAnswer(
                    id=int(ar["id"]),
                    vocabulary_id=vid,
                    answer_text=str(ar["answer_text"]),
                    created_at=str(ar["created_at"]),
                )
            )

        items: list[VocabularyItem] = []
        for r in rows:
            vid = int(r["id"])
            items.append(
                VocabularyItem(
                    id=vid,
                    uid=str(r["uid"]),
                    lesson_id=int(r["lesson_id"]),
                    sort_order=int(r["sort_order"]),
                    native_text=str(r["native_text"]),
                    foreign_text=str(r["foreign_text"]),
                    created_at=str(r["created_at"]),
                    updated_at=str(r["updated_at"]),
                    consecutive_correct=int(r["consecutive_correct"]),
                    is_mastered=bool(r["is_mastered"]),
                    total_correct=int(r["total_correct"]),
                    total_wrong=int(r["total_wrong"]),
                    mastered_at=r["mastered_at"],
                    last_answered_at=r["last_answered_at"],
                    accepted_answers=by_vocab.get(vid, []),
                )
            )
        return items

    def get_progress_row(self, lesson_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetchone("SELECT * FROM lesson_progress WHERE lesson_id = ?;", (lesson_id,))

    def get_last_exam_vocab_ids(self, lesson_id: int) -> list[int]:
        row = self.db.fetchone(
            "SELECT last_exam_vocab_ids FROM lesson_progress WHERE lesson_id = ?;",
            (lesson_id,),
        )
        if not row or not row["last_exam_vocab_ids"]:
            return []
        try:
            data = json.loads(row["last_exam_vocab_ids"])
            return [int(x) for x in data if isinstance(x, int) or str(x).isdigit()]
        except (ValueError, TypeError):
            return []

    def touch_opened(self, lesson_id: int) -> None:
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute("UPDATE lessons SET last_opened_at = ? WHERE id = ?;", (now, lesson_id))
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES ('last_active_lesson_id', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
                """,
                (str(lesson_id), now),
            )

    def create_lesson_raw(
        self,
        name: str,
        header: str,
        source_language_id: int,
        target_language_id: int,
        words: list[tuple[str, str]],
    ) -> int:
        now = utc_now_iso()
        lesson_uid = str(uuid.uuid4())
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO lessons (
                    uid, name, header, source_language_id, target_language_id,
                    created_at, updated_at, last_opened_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL);
                """,
                (lesson_uid, name, header, source_language_id, target_language_id, now, now),
            )
            lesson_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO lesson_progress (
                    lesson_id, status, learning_completed, current_exam_streak,
                    longest_exam_streak, ever_passed, last_exam_vocab_ids
                )
                VALUES (?, ?, 0, 0, 0, 0, '[]');
                """,
                (lesson_id, STATUS_NOT_STARTED),
            )
            for idx, (native_text, foreign_text) in enumerate(words, start=1):
                v_cur = conn.execute(
                    """
                    INSERT INTO vocabulary (
                        uid, lesson_id, sort_order, native_text, foreign_text, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (str(uuid.uuid4()), lesson_id, idx, native_text, foreign_text, now, now),
                )
                vid = int(v_cur.lastrowid)
                conn.execute(
                    """
                    INSERT INTO word_progress (
                        vocabulary_id, lesson_id, consecutive_correct, is_mastered, total_correct, total_wrong
                    )
                    VALUES (?, ?, 0, 0, 0, 0);
                    """,
                    (vid, lesson_id),
                )
        return lesson_id

    def delete_lesson(self, lesson_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM lessons WHERE id = ?;", (lesson_id,))
            conn.execute(
                "UPDATE settings SET value = '' WHERE key = 'last_active_lesson_id' AND value = ?;",
                (str(lesson_id),),
            )

    def list_accepted_answers(self, vocabulary_id: int) -> list[AcceptedAnswer]:
        rows = self.db.fetchall(
            "SELECT id, vocabulary_id, answer_text, created_at FROM accepted_answers WHERE vocabulary_id = ? ORDER BY id ASC;",
            (vocabulary_id,),
        )
        return [
            AcceptedAnswer(
                id=int(r["id"]),
                vocabulary_id=int(r["vocabulary_id"]),
                answer_text=str(r["answer_text"]),
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]

    def add_accepted_answer(self, vocabulary_id: int, answer_text: str) -> AcceptedAnswer:
        clean = " ".join(answer_text.strip().split())
        if not clean:
            raise ValueError("Accepted answer cannot be empty.")
        now = utc_now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO accepted_answers (vocabulary_id, answer_text, created_at)
                VALUES (?, ?, ?);
                """,
                (vocabulary_id, clean, now),
            )
            aid = int(cur.lastrowid)
        return AcceptedAnswer(id=aid, vocabulary_id=vocabulary_id, answer_text=clean, created_at=now)

    def delete_accepted_answer(self, accepted_answer_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM accepted_answers WHERE id = ?;", (accepted_answer_id,))
