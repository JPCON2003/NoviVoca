"""Stage 1 (Learning Mode) engine implementing the exact NoviVoca 5-in-a-row algorithm."""

from __future__ import annotations

from typing import Optional

from novivoca.config.constants import (
    MIN_WORDS_FOR_OFFICIAL_STUDY,
    REQUIRED_CONSECUTIVE_LEARNING,
    STAGE_LEARNING,
    STATUS_EXAM,
    STATUS_LEARNING,
    STATUS_PASSED,
)
from novivoca.core.answer_checker import check_answer
from novivoca.core.sorting import sort_texts_alphabetically
from novivoca.database.connection import Database, local_today_iso, utc_now_iso
from novivoca.database.repositories import LessonRepository
from novivoca.models.domain import LearningState, LearningSubmitResult, VocabularyItem


class LessonNotEligibleError(ValueError):
    """Raised when a draft lesson (< 20 words) attempts to start official 5+5 progression."""


class LearningEngine:
    """Controls Stage 1 (Learning Mode) progression and immediate SQLite persistence."""

    def __init__(self, db: Database, lesson_repo: LessonRepository) -> None:
        self.db = db
        self.lesson_repo = lesson_repo
        # Non-destructive practice session state for repeating an already-passed lesson:
        # maps lesson_id -> {vocab_id: consecutive_count}, current_vocab_id, correct, wrong
        self._practice_sessions: dict[int, dict] = {}

    def _get_sorted_vocab(self, lesson_id: int) -> tuple[list[VocabularyItem], str]:
        lesson = self.lesson_repo.get_summary(lesson_id)
        if lesson is None:
            raise ValueError(f"Lesson {lesson_id} not found.")
        vocab = self.lesson_repo.get_vocabulary(lesson_id)
        sorted_vocab = sort_texts_alphabetically(
            vocab,
            key_func=lambda v: v.native_text,
            collation_locale=lesson.source_language.collation_locale,
        )
        return sorted_vocab, lesson.target_language.code

    def _lesson_answer_totals(self, lesson_id: int) -> tuple[int, int]:
        row = self.db.fetchone(
            """
            SELECT
                COALESCE(SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END), 0) AS c_cnt,
                COALESCE(SUM(CASE WHEN is_correct = 0 THEN 1 ELSE 0 END), 0) AS w_cnt
            FROM answer_history
            WHERE lesson_id = ? AND stage = ?;
            """,
            (lesson_id, STAGE_LEARNING),
        )
        if not row:
            return 0, 0
        return int(row["c_cnt"]), int(row["w_cnt"])

    def start_practice_session(self, lesson_id: int) -> LearningState:
        """Start a non-destructive Stage 1 practice session on an already-passed lesson."""
        lesson = self.lesson_repo.get_summary(lesson_id)
        if lesson is None:
            raise ValueError(f"Lesson {lesson_id} not found.")
        sorted_vocab, _ = self._get_sorted_vocab(lesson_id)
        self._practice_sessions[lesson_id] = {
            "streaks": {v.id: 0 for v in sorted_vocab},
            "current_vocab_id": sorted_vocab[0].id if sorted_vocab else None,
            "correct": 0,
            "wrong": 0,
        }
        self.lesson_repo.touch_opened(lesson_id)
        return self.get_state(lesson_id, practice_mode=True)

    def get_state(self, lesson_id: int, practice_mode: bool = False) -> LearningState:
        lesson = self.lesson_repo.get_summary(lesson_id)
        if lesson is None:
            raise ValueError(f"Lesson {lesson_id} not found.")

        if not practice_mode and lesson.word_count < MIN_WORDS_FOR_OFFICIAL_STUDY:
            raise LessonNotEligibleError(
                f"Lesson requires at least {MIN_WORDS_FOR_OFFICIAL_STUDY} words for official study."
            )

        sorted_vocab, _ = self._get_sorted_vocab(lesson_id)

        if practice_mode:
            if lesson_id not in self._practice_sessions:
                return self.start_practice_session(lesson_id)
            ps = self._practice_sessions[lesson_id]
            streaks: dict[int, int] = ps["streaks"]
            unmastered: list[VocabularyItem] = []
            mastered_count = 0
            for v in sorted_vocab:
                st = streaks.get(v.id, 0)
                if st >= REQUIRED_CONSECUTIVE_LEARNING:
                    mastered_count += 1
                else:
                    clone = VocabularyItem(
                        id=v.id,
                        uid=v.uid,
                        lesson_id=v.lesson_id,
                        sort_order=v.sort_order,
                        native_text=v.native_text,
                        foreign_text=v.foreign_text,
                        created_at=v.created_at,
                        updated_at=v.updated_at,
                        consecutive_correct=st,
                        is_mastered=False,
                        total_correct=v.total_correct,
                        total_wrong=v.total_wrong,
                        mastered_at=v.mastered_at,
                        last_answered_at=v.last_answered_at,
                        accepted_answers=list(v.accepted_answers),
                    )
                    unmastered.append(clone)
            cur_id = ps["current_vocab_id"]
            cur_word = next((w for w in unmastered if w.id == cur_id), None)
            if cur_word is None and unmastered:
                cur_word = unmastered[0]
                ps["current_vocab_id"] = cur_word.id
            return LearningState(
                lesson=lesson,
                unmastered_words=unmastered,
                current_word=cur_word,
                mastered_count=mastered_count,
                total_words=len(sorted_vocab),
                remaining_count=len(unmastered),
                lesson_correct_answers=ps["correct"],
                lesson_wrong_answers=ps["wrong"],
                learning_completed=(len(unmastered) == 0 and len(sorted_vocab) > 0),
                is_practice_mode=True,
            )

        # Official Stage 1 state persisted in SQLite
        unmastered = [v for v in sorted_vocab if not v.is_mastered]
        mastered_count = len(sorted_vocab) - len(unmastered)
        lp = self.lesson_repo.get_progress_row(lesson_id)
        cur_id: Optional[int] = lp["current_vocab_id"] if lp else None
        cur_word = next((w for w in unmastered if w.id == cur_id), None)
        if cur_word is None and unmastered:
            cur_word = unmastered[0]
            with self.db.transaction() as conn:
                conn.execute(
                    "UPDATE lesson_progress SET current_vocab_id = ? WHERE lesson_id = ?;",
                    (cur_word.id, lesson_id),
                )

        correct_total, wrong_total = self._lesson_answer_totals(lesson_id)
        learning_completed = bool(lp["learning_completed"]) if lp else False
        if len(unmastered) == 0 and len(sorted_vocab) >= MIN_WORDS_FOR_OFFICIAL_STUDY and not learning_completed:
            learning_completed = True

        return LearningState(
            lesson=lesson,
            unmastered_words=unmastered,
            current_word=cur_word,
            mastered_count=mastered_count,
            total_words=len(sorted_vocab),
            remaining_count=len(unmastered),
            lesson_correct_answers=correct_total,
            lesson_wrong_answers=wrong_total,
            learning_completed=learning_completed,
            is_practice_mode=False,
        )

    def submit_answer(
        self,
        lesson_id: int,
        user_answer: str,
        practice_mode: bool = False,
    ) -> LearningSubmitResult:
        """Process one user translation in Stage 1 according to the exact 5+5 rules."""
        state = self.get_state(lesson_id, practice_mode=practice_mode)
        if state.current_word is None or state.learning_completed:
            raise ValueError("Learning stage is already completed for this lesson.")

        word = state.current_word
        unmastered = state.unmastered_words
        current_idx = next(i for i, w in enumerate(unmastered) if w.id == word.id)
        target_code = state.lesson.target_language.code
        accepted_alts = [aa.answer_text for aa in word.accepted_answers]
        is_correct = check_answer(user_answer, word.foreign_text, accepted_alts, target_code)

        now = utc_now_iso()
        today = local_today_iso()

        if practice_mode:
            ps = self._practice_sessions[lesson_id]
            if is_correct:
                new_streak = min(REQUIRED_CONSECUTIVE_LEARNING, ps["streaks"].get(word.id, 0) + 1)
                ps["streaks"][word.id] = new_streak
                ps["correct"] += 1
                just_mastered = new_streak >= REQUIRED_CONSECUTIVE_LEARNING
                remaining_after = [w for w in unmastered if ps["streaks"].get(w.id, 0) < REQUIRED_CONSECUTIVE_LEARNING]
                if not remaining_after:
                    ps["current_vocab_id"] = None
                else:
                    # Find next unmastered word strictly after current_idx; wrap to 0 if at end
                    after_items = [w for w in unmastered[current_idx + 1 :] if ps["streaks"].get(w.id, 0) < REQUIRED_CONSECUTIVE_LEARNING]
                    next_word = after_items[0] if after_items else remaining_after[0]
                    ps["current_vocab_id"] = next_word.id
                reset_to_start = False
            else:
                new_streak = 0
                ps["streaks"][word.id] = 0
                ps["wrong"] += 1
                just_mastered = False
                ps["current_vocab_id"] = unmastered[0].id
                reset_to_start = True

            # Record practice answer in statistics history & word attempt totals WITHOUT altering official mastery or Passed status!
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    UPDATE word_progress
                    SET total_correct = total_correct + ?,
                        total_wrong = total_wrong + ?,
                        last_answered_at = ?
                    WHERE vocabulary_id = ?;
                    """,
                    (1 if is_correct else 0, 0 if is_correct else 1, now, word.id),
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
                        lesson_id,
                        word.id,
                        STAGE_LEARNING,
                        word.native_text,
                        word.foreign_text,
                        user_answer,
                        1 if is_correct else 0,
                        now,
                        today,
                    ),
                )
                conn.execute(
                    "UPDATE lesson_progress SET last_activity_at = ? WHERE lesson_id = ?;",
                    (now, lesson_id),
                )
                conn.execute("UPDATE lessons SET last_opened_at = ? WHERE id = ?;", (now, lesson_id))

            next_state = self.get_state(lesson_id, practice_mode=True)
            return LearningSubmitResult(
                word=word,
                user_answer=user_answer,
                expected_answer=word.foreign_text,
                accepted_alternatives=accepted_alts,
                is_correct=is_correct,
                new_consecutive=new_streak,
                just_mastered=just_mastered,
                stage_completed=next_state.learning_completed,
                reset_to_start=reset_to_start,
                next_state=next_state,
            )

        # Official Stage 1 atomic progression
        if is_correct:
            new_streak = min(REQUIRED_CONSECUTIVE_LEARNING, word.consecutive_correct + 1)
            just_mastered = new_streak >= REQUIRED_CONSECUTIVE_LEARNING
            remaining_after = [w for w in unmastered if not (just_mastered and w.id == word.id)]
            stage_completed = len(remaining_after) == 0

            if stage_completed:
                next_vocab_id = None
            else:
                # Next unmastered word in alphabetical order; wrap around to start at end of list
                after_items = unmastered[current_idx + 1 :]
                next_vocab_id = after_items[0].id if after_items else remaining_after[0].id
            reset_to_start = False
        else:
            # Reset ONLY this word's consecutive counter; return to the very start of current unmastered list
            new_streak = 0
            just_mastered = False
            stage_completed = False
            next_vocab_id = unmastered[0].id
            reset_to_start = True

        new_lesson_status = (
            STATUS_EXAM
            if stage_completed
            else (STATUS_PASSED if state.lesson.status == STATUS_PASSED else STATUS_LEARNING)
        )

        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE word_progress
                SET consecutive_correct = ?,
                    is_mastered = CASE WHEN ? = 1 THEN 1 ELSE is_mastered END,
                    mastered_at = CASE WHEN ? = 1 AND mastered_at IS NULL THEN ? ELSE mastered_at END,
                    total_correct = total_correct + ?,
                    total_wrong = total_wrong + ?,
                    last_answered_at = ?
                WHERE vocabulary_id = ?;
                """,
                (
                    new_streak,
                    1 if just_mastered else 0,
                    1 if just_mastered else 0,
                    now,
                    1 if is_correct else 0,
                    0 if is_correct else 1,
                    now,
                    word.id,
                ),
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
                    lesson_id,
                    word.id,
                    STAGE_LEARNING,
                    word.native_text,
                    word.foreign_text,
                    user_answer,
                    1 if is_correct else 0,
                    now,
                    today,
                ),
            )
            conn.execute(
                """
                UPDATE lesson_progress
                SET status = ?,
                    learning_completed = CASE WHEN ? = 1 THEN 1 ELSE learning_completed END,
                    learning_completed_at = CASE WHEN ? = 1 THEN ? ELSE learning_completed_at END,
                    current_vocab_id = ?,
                    last_activity_at = ?
                WHERE lesson_id = ?;
                """,
                (
                    new_lesson_status,
                    1 if stage_completed else 0,
                    1 if stage_completed else 0,
                    now,
                    next_vocab_id,
                    now,
                    lesson_id,
                ),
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

        next_state = self.get_state(lesson_id, practice_mode=False)
        return LearningSubmitResult(
            word=word,
            user_answer=user_answer,
            expected_answer=word.foreign_text,
            accepted_alternatives=accepted_alts,
            is_correct=is_correct,
            new_consecutive=new_streak,
            just_mastered=just_mastered,
            stage_completed=stage_completed,
            reset_to_start=reset_to_start,
            next_state=next_state,
        )
