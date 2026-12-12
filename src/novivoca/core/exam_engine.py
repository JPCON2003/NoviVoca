"""Stage 2 (Exam Mode) engine implementing the exact NoviVoca 5x 10/10 exam rules."""

from __future__ import annotations

import json
import random
from typing import Optional

from novivoca.config.constants import (
    EXAM_QUESTION_COUNT,
    MIN_WORDS_FOR_OFFICIAL_STUDY,
    REQUIRED_CONSECUTIVE_EXAMS,
    STAGE_EXAM,
    STATUS_EXAM,
    STATUS_PASSED,
)
from novivoca.core.answer_checker import check_answer
from novivoca.database.connection import Database, local_today_iso, utc_now_iso
from novivoca.database.repositories import LessonRepository
from novivoca.models.domain import ExamQuestionItem, ExamRecord, ExamSubmitResult


class ExamNotUnlockedError(ValueError):
    """Raised when Stage 2 exam is requested before Stage 1 learning is complete."""


class ExamEngine:
    """Manages exam generation, no-consecutive-overlap sampling, resume, autosave, and grading."""

    def __init__(self, db: Database, lesson_repo: LessonRepository) -> None:
        self.db = db
        self.lesson_repo = lesson_repo
        self._rng = random.SystemRandom()

    def _load_exam_record(self, exam_id: int) -> Optional[ExamRecord]:
        row = self.db.fetchone(
            """
            SELECT e.*, ls.name AS lesson_name
            FROM exams e
            INNER JOIN lessons ls ON ls.id = e.lesson_id
            WHERE e.id = ?;
            """,
            (exam_id,),
        )
        if not row:
            return None

        q_rows = self.db.fetchall(
            """
            SELECT
                eq.id, eq.exam_id, eq.vocabulary_id, eq.question_order,
                eq.prompt_text, eq.expected_text,
                COALESCE(ea.user_answer, '') AS user_answer,
                ea.is_correct
            FROM exam_questions eq
            LEFT JOIN exam_answers ea ON ea.exam_question_id = eq.id
            WHERE eq.exam_id = ?
            ORDER BY eq.question_order ASC;
            """,
            (exam_id,),
        )

        # Load accepted alternatives per vocabulary_id
        vocab_ids = [int(r["vocabulary_id"]) for r in q_rows if r["vocabulary_id"] is not None]
        alt_map: dict[int, list[str]] = {}
        if vocab_ids:
            placeholders = ",".join("?" for _ in vocab_ids)
            alt_rows = self.db.fetchall(
                f"SELECT vocabulary_id, answer_text FROM accepted_answers WHERE vocabulary_id IN ({placeholders}) ORDER BY id ASC;",
                tuple(vocab_ids),
            )
            for ar in alt_rows:
                alt_map.setdefault(int(ar["vocabulary_id"]), []).append(str(ar["answer_text"]))

        questions = [
            ExamQuestionItem(
                id=int(r["id"]),
                exam_id=int(r["exam_id"]),
                vocabulary_id=int(r["vocabulary_id"]) if r["vocabulary_id"] is not None else None,
                question_order=int(r["question_order"]),
                prompt_text=str(r["prompt_text"]),
                expected_text=str(r["expected_text"]),
                user_answer=str(r["user_answer"]),
                is_correct=None if r["is_correct"] is None else bool(r["is_correct"]),
                accepted_alternatives=alt_map.get(int(r["vocabulary_id"]), [])
                if r["vocabulary_id"] is not None
                else [],
            )
            for r in q_rows
        ]

        return ExamRecord(
            id=int(row["id"]),
            lesson_id=int(row["lesson_id"]),
            lesson_name=str(row["lesson_name"]),
            exam_number=int(row["exam_number"]),
            status=str(row["status"]),
            started_at=str(row["started_at"]),
            completed_at=row["completed_at"],
            duration_seconds=int(row["duration_seconds"]),
            total_questions=int(row["total_questions"]),
            correct_count=int(row["correct_count"]),
            wrong_count=int(row["wrong_count"]),
            score_percent=float(row["score_percent"]),
            passed=bool(row["passed"]),
            streak_after=int(row["streak_after"]),
            questions=questions,
        )

    def get_exam(self, exam_id: int) -> Optional[ExamRecord]:
        return self._load_exam_record(exam_id)

    def get_in_progress_exam(self, lesson_id: int) -> Optional[ExamRecord]:
        row = self.db.fetchone(
            """
            SELECT id FROM exams
            WHERE lesson_id = ? AND status = 'in_progress'
            ORDER BY id DESC LIMIT 1;
            """,
            (lesson_id,),
        )
        if not row:
            return None
        return self._load_exam_record(int(row["id"]))

    def get_or_create_exam(self, lesson_id: int) -> ExamRecord:
        """Resume an existing in-progress exam or generate a new 10-word exam.

        Guarantees:
        - Stage 1 learning must be completed and lesson must have >= 20 words.
        - Closing the app never allows rerolling an unfinished exam.
        - Zero overlap with the immediately previous exam's 10 vocabulary IDs.
        - Order is strictly randomized independent of CSV order.
        """
        lesson = self.lesson_repo.get_summary(lesson_id)
        if lesson is None:
            raise ValueError(f"Lesson {lesson_id} not found.")
        if lesson.word_count < MIN_WORDS_FOR_OFFICIAL_STUDY:
            raise ExamNotUnlockedError(
                f"Lesson requires at least {MIN_WORDS_FOR_OFFICIAL_STUDY} words to take an exam."
            )
        if not lesson.learning_completed:
            raise ExamNotUnlockedError("Stage 1 learning must be completed before starting exams.")

        existing = self.get_in_progress_exam(lesson_id)
        if existing is not None:
            self.lesson_repo.touch_opened(lesson_id)
            return existing

        all_vocab = self.lesson_repo.get_vocabulary(lesson_id)
        previous_ids = set(self.lesson_repo.get_last_exam_vocab_ids(lesson_id))

        eligible = [v for v in all_vocab if v.id not in previous_ids]
        if len(eligible) < EXAM_QUESTION_COUNT:
            # Safety fallback only if vocab count was somehow modified inconsistently
            raise ExamNotUnlockedError(
                f"Not enough eligible words ({len(eligible)}) outside previous exam."
            )

        selected = self._rng.sample(eligible, EXAM_QUESTION_COUNT)
        self._rng.shuffle(selected)

        now = utc_now_iso()
        today = local_today_iso()

        with self.db.transaction() as conn:
            num_row = conn.execute(
                "SELECT COALESCE(MAX(exam_number), 0) AS m FROM exams WHERE lesson_id = ?;",
                (lesson_id,),
            ).fetchone()
            next_num = int(num_row["m"]) + 1 if num_row else 1

            cur = conn.execute(
                """
                INSERT INTO exams (
                    lesson_id, exam_number, status, started_at, completed_at,
                    exam_date, duration_seconds, total_questions, correct_count,
                    wrong_count, score_percent, passed, streak_after
                )
                VALUES (?, ?, 'in_progress', ?, NULL, ?, 0, ?, 0, 0, 0.0, 0, 0);
                """,
                (lesson_id, next_num, now, today, EXAM_QUESTION_COUNT),
            )
            exam_id = int(cur.lastrowid)

            for order_idx, item in enumerate(selected, start=1):
                q_cur = conn.execute(
                    """
                    INSERT INTO exam_questions (
                        exam_id, vocabulary_id, question_order, prompt_text, expected_text
                    )
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (exam_id, item.id, order_idx, item.native_text, item.foreign_text),
                )
                q_id = int(q_cur.lastrowid)
                conn.execute(
                    """
                    INSERT INTO exam_answers (exam_id, exam_question_id, user_answer, is_correct, updated_at)
                    VALUES (?, ?, '', NULL, ?);
                    """,
                    (exam_id, q_id, now),
                )

            conn.execute("UPDATE lessons SET last_opened_at = ? WHERE id = ?;", (now, lesson_id))
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES ('last_active_lesson_id', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
                """,
                (str(lesson_id), now),
            )

        exam = self._load_exam_record(exam_id)
        assert exam is not None
        return exam

    def save_draft_answers(
        self,
        exam_id: int,
        answers_by_question_id: dict[int, str],
        elapsed_seconds: Optional[int] = None,
    ) -> None:
        """Persist typed answers and elapsed duration for an in-progress exam without grading."""
        now = utc_now_iso()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT status FROM exams WHERE id = ?;", (exam_id,)).fetchone()
            if not row or row["status"] != "in_progress":
                return
            for q_id, answer in answers_by_question_id.items():
                conn.execute(
                    """
                    UPDATE exam_answers
                    SET user_answer = ?, updated_at = ?
                    WHERE exam_id = ? AND exam_question_id = ?;
                    """,
                    (answer, now, exam_id, q_id),
                )
            if elapsed_seconds is not None and elapsed_seconds >= 0:
                conn.execute(
                    "UPDATE exams SET duration_seconds = ? WHERE id = ?;",
                    (int(elapsed_seconds), exam_id),
                )

    def submit_exam(
        self,
        exam_id: int,
        answers_by_question_id: dict[int, str],
        duration_seconds: int,
    ) -> ExamSubmitResult:
        """Grade all 10 exam answers at once, update 5-in-a-row streak, and persist results."""
        exam = self._load_exam_record(exam_id)
        if exam is None:
            raise ValueError(f"Exam {exam_id} not found.")
        if exam.status != "in_progress":
            raise ValueError(f"Exam {exam_id} is already completed.")

        lesson = self.lesson_repo.get_summary(exam.lesson_id)
        if lesson is None:
            raise ValueError(f"Lesson {exam.lesson_id} not found.")

        target_code = lesson.target_language.code
        now = utc_now_iso()
        today = local_today_iso()

        correct_count = 0
        wrong_count = 0
        graded: list[tuple[ExamQuestionItem, str, bool]] = []

        for q in exam.questions:
            user_ans = answers_by_question_id.get(q.id, q.user_answer)
            is_ok = check_answer(user_ans, q.expected_text, q.accepted_alternatives, target_code)
            if is_ok:
                correct_count += 1
            else:
                wrong_count += 1
            graded.append((q, user_ans, is_ok))

        total_q = len(exam.questions)
        score_percent = round((correct_count / total_q) * 100.0, 1) if total_q > 0 else 0.0
        exam_passed = correct_count == total_q and total_q == EXAM_QUESTION_COUNT

        lp = self.lesson_repo.get_progress_row(exam.lesson_id)
        prev_streak = int(lp["current_exam_streak"]) if lp else 0
        prev_longest = int(lp["longest_exam_streak"]) if lp else 0
        prev_status = str(lp["status"]) if lp else STATUS_EXAM
        was_passed = prev_status == STATUS_PASSED

        if exam_passed:
            new_streak = prev_streak + 1
            new_longest = max(prev_longest, new_streak)
        else:
            new_streak = 0
            new_longest = prev_longest

        lesson_just_passed = False
        if was_passed:
            # Section 11: Repeating an already-passed lesson never automatically strips Passed status!
            new_status = STATUS_PASSED
        elif new_streak >= REQUIRED_CONSECUTIVE_EXAMS:
            new_status = STATUS_PASSED
            lesson_just_passed = True
        else:
            new_status = STATUS_EXAM

        used_vocab_ids = [q.vocabulary_id for q in exam.questions if q.vocabulary_id is not None]
        used_json = json.dumps(used_vocab_ids)

        with self.db.transaction() as conn:
            for q, user_ans, is_ok in graded:
                conn.execute(
                    """
                    UPDATE exam_answers
                    SET user_answer = ?, is_correct = ?, updated_at = ?
                    WHERE exam_id = ? AND exam_question_id = ?;
                    """,
                    (user_ans, 1 if is_ok else 0, now, exam_id, q.id),
                )
                conn.execute(
                    """
                    INSERT INTO answer_history (
                        lesson_id, vocabulary_id, stage, prompt_text, expected_text,
                        user_answer, is_correct, answered_at, answer_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        exam.lesson_id,
                        q.vocabulary_id,
                        STAGE_EXAM,
                        q.prompt_text,
                        q.expected_text,
                        user_ans,
                        1 if is_ok else 0,
                        now,
                        today,
                    ),
                )
                if q.vocabulary_id is not None:
                    # Update lifetime attempt stats without altering Stage 1 mastery!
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

            conn.execute(
                """
                UPDATE exams
                SET status = 'completed',
                    completed_at = ?,
                    duration_seconds = ?,
                    correct_count = ?,
                    wrong_count = ?,
                    score_percent = ?,
                    passed = ?,
                    streak_after = ?
                WHERE id = ?;
                """,
                (
                    now,
                    max(0, int(duration_seconds)),
                    correct_count,
                    wrong_count,
                    score_percent,
                    1 if exam_passed else 0,
                    new_streak,
                    exam_id,
                ),
            )

            conn.execute(
                """
                UPDATE lesson_progress
                SET status = ?,
                    current_exam_streak = ?,
                    longest_exam_streak = ?,
                    ever_passed = CASE WHEN ? = 'passed' THEN 1 ELSE ever_passed END,
                    passed_at = CASE WHEN ? = 1 THEN ? ELSE passed_at END,
                    last_exam_vocab_ids = ?,
                    last_activity_at = ?
                WHERE lesson_id = ?;
                """,
                (
                    new_status,
                    new_streak,
                    new_longest,
                    new_status,
                    1 if lesson_just_passed else 0,
                    now,
                    used_json,
                    now,
                    exam.lesson_id,
                ),
            )

        completed_exam = self._load_exam_record(exam_id)
        assert completed_exam is not None
        return ExamSubmitResult(
            exam=completed_exam,
            current_streak=new_streak,
            longest_streak=new_longest,
            lesson_just_passed=lesson_just_passed,
            lesson_status=new_status,
        )

    def get_recent_streak_history(self, lesson_id: int) -> list[ExamRecord]:
        """Return the completed exams contributing to the current streak (up to 5)."""
        lp = self.lesson_repo.get_progress_row(lesson_id)
        streak = int(lp["current_exam_streak"]) if lp else 0
        if streak <= 0:
            return []
        limit = min(streak, REQUIRED_CONSECUTIVE_EXAMS)
        rows = self.db.fetchall(
            """
            SELECT id FROM exams
            WHERE lesson_id = ? AND status = 'completed'
            ORDER BY id DESC LIMIT ?;
            """,
            (lesson_id, limit),
        )
        records = [self._load_exam_record(int(r["id"])) for r in reversed(rows)]
        return [r for r in records if r is not None]
