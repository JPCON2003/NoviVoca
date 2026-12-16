"""Engine for quick 10-word practice tests in the Tests tab (All words, Hardest words, Per-lesson)."""

from __future__ import annotations

import json
import random
import sqlite3
from typing import Optional

from novivoca.config.constants import EXAM_QUESTION_COUNT, STAGE_EXAM
from novivoca.core.answer_checker import check_answer
from novivoca.database.connection import Database, local_today_iso, utc_now_iso
from novivoca.database.repositories import LessonRepository
from novivoca.models.domain import Language, PracticeTestQuestion, PracticeTestRecord

MODE_ALL_WORDS = "all_words"
MODE_HARDEST_WORDS = "hardest_words"


class InsufficientWordsForTestError(ValueError):
    """Raised when the selected test pool contains fewer than 10 vocabulary items."""

    def __init__(self, available: int, required: int = EXAM_QUESTION_COUNT) -> None:
        super().__init__(f"Pool contains {available} words; at least {required} required.")
        self.available = available
        self.required = required


def lesson_mode_key(lesson_id: int) -> str:
    return f"lesson:{lesson_id}"


def _row_to_lang(row: sqlite3.Row, prefix: str) -> Language:
    return Language(
        id=int(row[f"{prefix}id"]),
        code=str(row[f"{prefix}code"]),
        name_pl=str(row[f"{prefix}name_pl"]),
        name_en=str(row[f"{prefix}name_en"]),
        is_custom=bool(row[f"{prefix}is_custom"]),
        is_rtl=bool(row[f"{prefix}is_rtl"]),
        collation_locale=str(row[f"{prefix}collation_locale"]),
    )


class PracticeTestEngine:
    """Generates and grades 10-word practice tests without disrupting official 5+5 progression."""

    def __init__(self, db: Database, lesson_repo: LessonRepository) -> None:
        self.db = db
        self.lesson_repo = lesson_repo
        self._rng = random.SystemRandom()

    def _get_last_vocab_ids(self, mode_key: str) -> set[int]:
        row = self.db.fetchone(
            "SELECT last_vocab_ids FROM practice_test_state WHERE mode_key = ?;",
            (mode_key,),
        )
        if not row or not row["last_vocab_ids"]:
            return set()
        try:
            data = json.loads(row["last_vocab_ids"])
            return {int(x) for x in data if isinstance(x, int) or str(x).isdigit()}
        except (ValueError, TypeError):
            return set()

    def _save_last_vocab_ids(self, conn: sqlite3.Connection, mode_key: str, vocab_ids: list[int], now: str) -> None:
        conn.execute(
            """
            INSERT INTO practice_test_state (mode_key, last_vocab_ids, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(mode_key) DO UPDATE SET
                last_vocab_ids = excluded.last_vocab_ids,
                updated_at = excluded.updated_at;
            """,
            (mode_key, json.dumps(vocab_ids), now),
        )

    def _load_candidates(self, lesson_id: Optional[int] = None) -> list[sqlite3.Row]:
        where = "WHERE v.lesson_id = ?" if lesson_id is not None else ""
        params = (lesson_id,) if lesson_id is not None else ()
        return self.db.fetchall(
            f"""
            SELECT
                v.id AS vocabulary_id,
                v.lesson_id,
                v.native_text,
                v.foreign_text,
                ls.name AS lesson_name,
                src.id AS src_id, src.code AS src_code, src.name_pl AS src_name_pl,
                src.name_en AS src_name_en, src.is_custom AS src_is_custom,
                src.is_rtl AS src_is_rtl, src.collation_locale AS src_collation_locale,
                dst.id AS dst_id, dst.code AS dst_code, dst.name_pl AS dst_name_pl,
                dst.name_en AS dst_name_en, dst.is_custom AS dst_is_custom,
                dst.is_rtl AS dst_is_rtl, dst.collation_locale AS dst_collation_locale,
                COALESCE(wp.total_correct, 0) AS total_correct,
                COALESCE(wp.total_wrong, 0) AS total_wrong,
                COALESCE(wp.consecutive_correct, 0) AS consecutive_correct,
                COALESCE(wp.is_mastered, 0) AS is_mastered
            FROM vocabulary v
            INNER JOIN lessons ls ON ls.id = v.lesson_id
            INNER JOIN languages src ON src.id = ls.source_language_id
            INNER JOIN languages dst ON dst.id = ls.target_language_id
            LEFT JOIN word_progress wp ON wp.vocabulary_id = v.id
            {where};
            """,
            params,
        )

    def _load_alternatives(self, vocab_ids: list[int]) -> dict[int, list[str]]:
        if not vocab_ids:
            return {}
        placeholders = ",".join("?" for _ in vocab_ids)
        rows = self.db.fetchall(
            f"SELECT vocabulary_id, answer_text FROM accepted_answers WHERE vocabulary_id IN ({placeholders}) ORDER BY id ASC;",
            tuple(vocab_ids),
        )
        out: dict[int, list[str]] = {}
        for r in rows:
            out.setdefault(int(r["vocabulary_id"]), []).append(str(r["answer_text"]))
        return out

    def get_overview_counts(self) -> tuple[int, int]:
        """Return (total_words_across_all_lessons, words_with_mistakes_count)."""
        row = self.db.fetchone(
            """
            SELECT
                COUNT(*) AS total_cnt,
                COALESCE(SUM(CASE WHEN COALESCE(wp.total_wrong, 0) > 0 THEN 1 ELSE 0 END), 0) AS wrong_cnt
            FROM vocabulary v
            LEFT JOIN word_progress wp ON wp.vocabulary_id = v.id;
            """
        )
        if not row:
            return 0, 0
        return int(row["total_cnt"]), int(row["wrong_cnt"])

    def _build_questions(self, rows: list[sqlite3.Row]) -> list[PracticeTestQuestion]:
        vids = [int(r["vocabulary_id"]) for r in rows]
        alt_map = self._load_alternatives(vids)
        questions: list[PracticeTestQuestion] = []
        for idx, r in enumerate(rows, start=1):
            vid = int(r["vocabulary_id"])
            questions.append(
                PracticeTestQuestion(
                    question_order=idx,
                    vocabulary_id=vid,
                    lesson_id=int(r["lesson_id"]),
                    lesson_name=str(r["lesson_name"]),
                    source_language=_row_to_lang(r, "src_"),
                    target_language=_row_to_lang(r, "dst_"),
                    prompt_text=str(r["native_text"]),
                    expected_text=str(r["foreign_text"]),
                    accepted_alternatives=alt_map.get(vid, []),
                )
            )
        return questions

    def generate_test(self, mode_key: str) -> PracticeTestRecord:
        """Generate a 10-word test for All words, Hardest words, or a specific lesson."""
        if mode_key == MODE_ALL_WORDS:
            candidates = self._load_candidates()
            if len(candidates) < EXAM_QUESTION_COUNT:
                raise InsufficientWordsForTestError(len(candidates))
            prev_ids = self._get_last_vocab_ids(mode_key)
            eligible = [r for r in candidates if int(r["vocabulary_id"]) not in prev_ids]
            pool = eligible if len(eligible) >= EXAM_QUESTION_COUNT else candidates
            chosen = self._rng.sample(pool, EXAM_QUESTION_COUNT)
            self._rng.shuffle(chosen)
            return PracticeTestRecord(
                mode_key=mode_key,
                mode_kind=MODE_ALL_WORDS,
                lesson_id=None,
                lesson_name=None,
                questions=self._build_questions(chosen),
            )

        if mode_key == MODE_HARDEST_WORDS:
            candidates = self._load_candidates()
            if len(candidates) < EXAM_QUESTION_COUNT:
                raise InsufficientWordsForTestError(len(candidates))
            prev_ids = self._get_last_vocab_ids(mode_key)

            def _hardest_rank(r: sqlite3.Row) -> tuple[int, float, int]:
                w = int(r["total_wrong"])
                c = int(r["total_correct"])
                tot = w + c
                acc = (c / tot) if tot > 0 else 0.5
                return (-w, acc, int(r["consecutive_correct"]))

            mistaken = [r for r in candidates if int(r["total_wrong"]) > 0]
            mistaken.sort(key=_hardest_rank)
            mistaken_total = len(mistaken)
            supplemented = False

            if mistaken_total >= EXAM_QUESTION_COUNT:
                # Prioritize hardest words (top 25 hardest pool to keep variation while staying focused)
                top_pool = mistaken[: max(20, min(len(mistaken), 30))]
                fresh = [r for r in top_pool if int(r["vocabulary_id"]) not in prev_ids]
                if len(fresh) >= EXAM_QUESTION_COUNT:
                    chosen = self._rng.sample(fresh[:20], EXAM_QUESTION_COUNT)
                else:
                    all_fresh = [r for r in mistaken if int(r["vocabulary_id"]) not in prev_ids]
                    if len(all_fresh) >= EXAM_QUESTION_COUNT:
                        chosen = self._rng.sample(all_fresh[:20], EXAM_QUESTION_COUNT)
                    else:
                        chosen = self._rng.sample(top_pool, EXAM_QUESTION_COUNT)
            else:
                # Fewer than 10 words have mistakes: include all mistaken words and supplement with least-mastered
                supplemented = True
                chosen = list(mistaken)
                chosen_ids = {int(r["vocabulary_id"]) for r in chosen}
                needed = EXAM_QUESTION_COUNT - len(chosen)
                others = [r for r in candidates if int(r["vocabulary_id"]) not in chosen_ids]
                # Prefer non-previous, unmastered/least-practiced words
                fresh_others = [r for r in others if int(r["vocabulary_id"]) not in prev_ids]
                supp_pool = fresh_others if len(fresh_others) >= needed else others
                supp_pool.sort(key=lambda r: (int(r["is_mastered"]), int(r["consecutive_correct"]), int(r["total_correct"])))
                window = supp_pool[: max(needed, min(len(supp_pool), needed * 2))]
                chosen.extend(self._rng.sample(window, needed))

            self._rng.shuffle(chosen)
            return PracticeTestRecord(
                mode_key=mode_key,
                mode_kind=MODE_HARDEST_WORDS,
                lesson_id=None,
                lesson_name=None,
                questions=self._build_questions(chosen),
                hardest_mistaken_count=mistaken_total,
                hardest_supplemented=supplemented,
            )

        if mode_key.startswith("lesson:"):
            lesson_id = int(mode_key.split(":", 1)[1])
            summary = self.lesson_repo.get_summary(lesson_id)
            if summary is None:
                raise ValueError(f"Lesson {lesson_id} not found.")
            candidates = self._load_candidates(lesson_id=lesson_id)
            if len(candidates) < EXAM_QUESTION_COUNT:
                raise InsufficientWordsForTestError(len(candidates))
            prev_ids = self._get_last_vocab_ids(mode_key)
            eligible = [r for r in candidates if int(r["vocabulary_id"]) not in prev_ids]
            pool = eligible if len(eligible) >= EXAM_QUESTION_COUNT else candidates
            chosen = self._rng.sample(pool, EXAM_QUESTION_COUNT)
            self._rng.shuffle(chosen)
            return PracticeTestRecord(
                mode_key=mode_key,
                mode_kind="lesson",
                lesson_id=lesson_id,
                lesson_name=summary.name,
                questions=self._build_questions(chosen),
            )

        raise ValueError(f"Unknown practice test mode: {mode_key}")

    def submit_test(
        self,
        record: PracticeTestRecord,
        answers_by_order: dict[int, str],
        duration_seconds: int,
    ) -> PracticeTestRecord:
        """Grade all 10 answers locally, record stats/history, and persist zero-overlap memory."""
        now = utc_now_iso()
        today = local_today_iso()

        correct = 0
        wrong = 0
        for q in record.questions:
            ans = answers_by_order.get(q.question_order, "")
            is_ok = check_answer(ans, q.expected_text, q.accepted_alternatives, q.target_language.code)
            q.user_answer = ans
            q.is_correct = is_ok
            if is_ok:
                correct += 1
            else:
                wrong += 1

        total = len(record.questions)
        record.correct_count = correct
        record.wrong_count = wrong
        record.duration_seconds = max(0, int(duration_seconds))
        record.score_percent = round((correct / total) * 100.0, 1) if total > 0 else 0.0
        record.is_graded = True

        used_ids = [q.vocabulary_id for q in record.questions]
        with self.db.transaction() as conn:
            for q in record.questions:
                is_ok = bool(q.is_correct)
                conn.execute(
                    """
                    INSERT INTO answer_history (
                        lesson_id, vocabulary_id, stage, prompt_text, expected_text,
                        user_answer, is_correct, answered_at, answer_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        q.lesson_id,
                        q.vocabulary_id,
                        STAGE_EXAM,
                        q.prompt_text,
                        q.expected_text,
                        q.user_answer,
                        1 if is_ok else 0,
                        now,
                        today,
                    ),
                )
                conn.execute(
                    """
                    UPDATE word_progress
                    SET total_correct = total_correct + ?,
                        total_wrong = total_wrong + ?,
                        last_answered_at = ?
                    WHERE vocabulary_id = ?;
                    """,
                    (1 if is_ok else 0, 0 if is_ok else 1, now, q.vocabulary_id),
                )
            self._save_last_vocab_ids(conn, record.mode_key, used_ids, now)

        return record
