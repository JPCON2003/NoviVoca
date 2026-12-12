"""Lesson CRUD, edit consequence logic, filtering/sorting, reset, and accepted answers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from novivoca.config.constants import (
    MAX_WORDS_PER_LESSON,
    MIN_WORDS_FOR_OFFICIAL_STUDY,
    STATUS_EXAM,
    STATUS_LEARNING,
    STATUS_NOT_STARTED,
    STATUS_PASSED,
)
from novivoca.core.csv_service import export_csv_file, find_duplicates
from novivoca.database.connection import Database, utc_now_iso
from novivoca.database.repositories import LanguageRepository, LessonRepository
from novivoca.models.domain import AcceptedAnswer, LessonSummary, VocabularyItem


@dataclass(frozen=True)
class EditedWordEntry:
    """Represents a word row submitted from the lesson editor.

    `vocab_id=None` indicates a newly added word.
    """

    vocab_id: Optional[int]
    native_text: str
    foreign_text: str


@dataclass(frozen=True)
class EditImpactSummary:
    metadata_only: bool
    modified_word_ids: list[int]
    added_count: int
    deleted_count: int
    will_lock_exam: bool
    will_reset_exam_streak: bool
    will_revoke_passed: bool


class LessonValidationError(ValueError):
    """Raised when lesson inputs violate domain rules."""


class LessonService:
    def __init__(
        self,
        db: Database,
        lesson_repo: LessonRepository,
        language_repo: LanguageRepository,
    ) -> None:
        self.db = db
        self.lesson_repo = lesson_repo
        self.language_repo = language_repo

    @staticmethod
    def _clean_text(text: str) -> str:
        return " ".join(text.strip().split())

    def _validate_words(self, pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
        if not pairs:
            raise LessonValidationError("Lesson must contain at least one vocabulary entry.")
        if len(pairs) > MAX_WORDS_PER_LESSON:
            raise LessonValidationError(
                f"Lesson cannot contain more than {MAX_WORDS_PER_LESSON} vocabulary entries."
            )
        cleaned: list[tuple[str, str]] = []
        for idx, (nat, for_) in enumerate(pairs, start=1):
            n_clean = self._clean_text(nat)
            f_clean = self._clean_text(for_)
            if not n_clean or not f_clean:
                raise LessonValidationError(f"Row {idx} contains an empty word or translation.")
            cleaned.append((n_clean, f_clean))

        dups = find_duplicates(cleaned)
        if dups:
            d = dups[0]
            raise LessonValidationError(
                f"Duplicate entry detected on row {d.row_number} (same as row {d.first_row_number})."
            )
        return cleaned

    def create_lesson(
        self,
        name: str,
        header: str,
        source_language_id: int,
        target_language_id: int,
        words: list[tuple[str, str]],
    ) -> LessonSummary:
        clean_name = self._clean_text(name)
        if not clean_name:
            raise LessonValidationError("Lesson name is required.")
        if source_language_id == target_language_id:
            raise LessonValidationError("Source and target languages cannot be identical.")
        if self.language_repo.get_by_id(source_language_id) is None:
            raise LessonValidationError("Source language does not exist.")
        if self.language_repo.get_by_id(target_language_id) is None:
            raise LessonValidationError("Target language does not exist.")

        clean_header = self._clean_text(header)
        clean_words = self._validate_words(words)

        lesson_id = self.lesson_repo.create_lesson_raw(
            name=clean_name,
            header=clean_header,
            source_language_id=source_language_id,
            target_language_id=target_language_id,
            words=clean_words,
        )
        summary = self.lesson_repo.get_summary(lesson_id)
        assert summary is not None
        return summary

    def analyze_edit_impact(
        self,
        lesson_id: int,
        edited_words: list[EditedWordEntry],
    ) -> EditImpactSummary:
        """Preview exact progress consequences before applying vocabulary edits (Section 24)."""
        summary = self.lesson_repo.get_summary(lesson_id)
        if summary is None:
            raise ValueError(f"Lesson {lesson_id} not found.")
        existing_list = self.lesson_repo.get_vocabulary(lesson_id)
        existing_map = {v.id: v for v in existing_list}

        kept_ids: set[int] = set()
        modified_ids: list[int] = []
        added_count = 0

        for entry in edited_words:
            n_clean = self._clean_text(entry.native_text)
            f_clean = self._clean_text(entry.foreign_text)
            if entry.vocab_id is None or entry.vocab_id not in existing_map:
                added_count += 1
            else:
                kept_ids.add(entry.vocab_id)
                old = existing_map[entry.vocab_id]
                if old.native_text != n_clean or old.foreign_text != f_clean:
                    modified_ids.append(entry.vocab_id)

        deleted_count = len(set(existing_map.keys()) - kept_ids)
        vocab_changed = bool(modified_ids) or added_count > 0 or deleted_count > 0

        if not vocab_changed:
            return EditImpactSummary(
                metadata_only=True,
                modified_word_ids=[],
                added_count=0,
                deleted_count=0,
                will_lock_exam=False,
                will_reset_exam_streak=False,
                will_revoke_passed=False,
            )

        remaining_total = len(edited_words)
        will_lock_exam = bool(modified_ids) or added_count > 0 or remaining_total < MIN_WORDS_FOR_OFFICIAL_STUDY
        will_reset_exam_streak = summary.current_exam_streak > 0 or summary.learning_completed
        will_revoke_passed = summary.status == STATUS_PASSED

        return EditImpactSummary(
            metadata_only=False,
            modified_word_ids=modified_ids,
            added_count=added_count,
            deleted_count=deleted_count,
            will_lock_exam=will_lock_exam,
            will_reset_exam_streak=will_reset_exam_streak,
            will_revoke_passed=will_revoke_passed,
        )

    def update_lesson(
        self,
        lesson_id: int,
        name: str,
        header: str,
        edited_words: Optional[list[EditedWordEntry]] = None,
    ) -> tuple[LessonSummary, EditImpactSummary]:
        """Update lesson metadata and optionally its vocabulary per Section 24 rules."""
        summary = self.lesson_repo.get_summary(lesson_id)
        if summary is None:
            raise ValueError(f"Lesson {lesson_id} not found.")

        clean_name = self._clean_text(name)
        if not clean_name:
            raise LessonValidationError("Lesson name is required.")
        clean_header = self._clean_text(header)
        now = utc_now_iso()

        if edited_words is None:
            with self.db.transaction() as conn:
                conn.execute(
                    "UPDATE lessons SET name = ?, header = ?, updated_at = ? WHERE id = ?;",
                    (clean_name, clean_header, now, lesson_id),
                )
            updated = self.lesson_repo.get_summary(lesson_id)
            assert updated is not None
            return updated, EditImpactSummary(True, [], 0, 0, False, False, False)

        # Validate new word list (count, empty cells, duplicates)
        raw_pairs = [(e.native_text, e.foreign_text) for e in edited_words]
        cleaned_pairs = self._validate_words(raw_pairs)
        normalized_entries = [
            EditedWordEntry(e.vocab_id, pair[0], pair[1])
            for e, pair in zip(edited_words, cleaned_pairs)
        ]

        impact = self.analyze_edit_impact(lesson_id, normalized_entries)

        if impact.metadata_only:
            # Update only name, header, and sort_order without touching progress!
            with self.db.transaction() as conn:
                conn.execute(
                    "UPDATE lessons SET name = ?, header = ?, updated_at = ? WHERE id = ?;",
                    (clean_name, clean_header, now, lesson_id),
                )
                for idx, entry in enumerate(normalized_entries, start=1):
                    if entry.vocab_id is not None:
                        conn.execute(
                            "UPDATE vocabulary SET sort_order = ? WHERE id = ? AND lesson_id = ?;",
                            (idx, entry.vocab_id, lesson_id),
                        )
            updated = self.lesson_repo.get_summary(lesson_id)
            assert updated is not None
            return updated, impact

        existing_list = self.lesson_repo.get_vocabulary(lesson_id)
        existing_ids = {v.id for v in existing_list}
        kept_ids = {e.vocab_id for e in normalized_entries if e.vocab_id is not None and e.vocab_id in existing_ids}
        deleted_ids = existing_ids - kept_ids
        modified_set = set(impact.modified_word_ids)

        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE lessons SET name = ?, header = ?, updated_at = ? WHERE id = ?;",
                (clean_name, clean_header, now, lesson_id),
            )

            # Delete removed vocabulary items (ON DELETE CASCADE cleans their word_progress & accepted_answers;
            # answer_history and exam_questions use ON DELETE SET NULL so historical statistics stay intact!)
            for del_id in deleted_ids:
                conn.execute("DELETE FROM vocabulary WHERE id = ? AND lesson_id = ?;", (del_id, lesson_id))

            # Update existing or insert added vocabulary items
            for idx, entry in enumerate(normalized_entries, start=1):
                if entry.vocab_id is not None and entry.vocab_id in existing_ids:
                    if entry.vocab_id in modified_set:
                        conn.execute(
                            """
                            UPDATE vocabulary
                            SET sort_order = ?, native_text = ?, foreign_text = ?, updated_at = ?
                            WHERE id = ? AND lesson_id = ?;
                            """,
                            (idx, entry.native_text, entry.foreign_text, now, entry.vocab_id, lesson_id),
                        )
                        # Reset learning progress ONLY for this modified word; preserve lifetime history!
                        conn.execute(
                            """
                            UPDATE word_progress
                            SET consecutive_correct = 0, is_mastered = 0, mastered_at = NULL
                            WHERE vocabulary_id = ?;
                            """,
                            (entry.vocab_id,),
                        )
                    else:
                        conn.execute(
                            "UPDATE vocabulary SET sort_order = ? WHERE id = ? AND lesson_id = ?;",
                            (idx, entry.vocab_id, lesson_id),
                        )
                else:
                    v_cur = conn.execute(
                        """
                        INSERT INTO vocabulary (
                            uid, lesson_id, sort_order, native_text, foreign_text, created_at, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?);
                        """,
                        (str(uuid.uuid4()), lesson_id, idx, entry.native_text, entry.foreign_text, now, now),
                    )
                    new_vid = int(v_cur.lastrowid)
                    conn.execute(
                        """
                        INSERT INTO word_progress (
                            vocabulary_id, lesson_id, consecutive_correct, is_mastered, total_correct, total_wrong
                        )
                        VALUES (?, ?, 0, 0, 0, 0);
                        """,
                        (new_vid, lesson_id),
                    )

            # Cancel any in-progress exam because vocabulary content changed
            conn.execute(
                "DELETE FROM exams WHERE lesson_id = ? AND status = 'in_progress';",
                (lesson_id,),
            )

            # Re-evaluate Stage 1 & Stage 2 eligibility
            counts = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_cnt,
                    COALESCE(SUM(CASE WHEN wp.is_mastered = 1 THEN 1 ELSE 0 END), 0) AS mastered_cnt,
                    COALESCE(SUM(CASE WHEN wp.consecutive_correct > 0 OR wp.is_mastered = 1 THEN 1 ELSE 0 END), 0) AS touched_cnt
                FROM vocabulary v
                INNER JOIN word_progress wp ON wp.vocabulary_id = v.id
                WHERE v.lesson_id = ?;
                """,
                (lesson_id,),
            ).fetchone()
            total_cnt = int(counts["total_cnt"])
            mastered_cnt = int(counts["mastered_cnt"])
            touched_cnt = int(counts["touched_cnt"])

            # If any word was modified or added, or lesson dropped below 20 words, Stage 2 is locked.
            # If only words were deleted and all remaining >= 20 words are still mastered, Stage 1 remains done
            # but Stage 2 streak is reset and Passed status is revoked so modified lesson must be re-certified.
            if (
                total_cnt >= MIN_WORDS_FOR_OFFICIAL_STUDY
                and mastered_cnt == total_cnt
                and not impact.will_lock_exam
            ):
                new_learning_done = 1
                new_status = STATUS_EXAM
            else:
                new_learning_done = 0
                if total_cnt < MIN_WORDS_FOR_OFFICIAL_STUDY or touched_cnt == 0:
                    new_status = STATUS_NOT_STARTED
                else:
                    new_status = STATUS_LEARNING

            conn.execute(
                """
                UPDATE lesson_progress
                SET status = ?,
                    learning_completed = ?,
                    learning_completed_at = CASE WHEN ? = 1 THEN learning_completed_at ELSE NULL END,
                    current_vocab_id = NULL,
                    current_exam_streak = 0,
                    passed_at = NULL,
                    last_exam_vocab_ids = '[]',
                    last_activity_at = ?
                WHERE lesson_id = ?;
                """,
                (new_status, new_learning_done, new_learning_done, now, lesson_id),
            )

        updated = self.lesson_repo.get_summary(lesson_id)
        assert updated is not None
        return updated, impact

    def reset_progress(self, lesson_id: int) -> LessonSummary:
        """Reset official learning & exam progress for a lesson (preserves historical stats)."""
        summary = self.lesson_repo.get_summary(lesson_id)
        if summary is None:
            raise ValueError(f"Lesson {lesson_id} not found.")
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE word_progress
                SET consecutive_correct = 0, is_mastered = 0, mastered_at = NULL
                WHERE lesson_id = ?;
                """,
                (lesson_id,),
            )
            conn.execute(
                "DELETE FROM exams WHERE lesson_id = ? AND status = 'in_progress';",
                (lesson_id,),
            )
            conn.execute(
                """
                UPDATE lesson_progress
                SET status = ?,
                    learning_completed = 0,
                    learning_completed_at = NULL,
                    current_vocab_id = NULL,
                    current_exam_streak = 0,
                    passed_at = NULL,
                    last_exam_vocab_ids = '[]',
                    last_activity_at = ?
                WHERE lesson_id = ?;
                """,
                (STATUS_NOT_STARTED, now, lesson_id),
            )
        updated = self.lesson_repo.get_summary(lesson_id)
        assert updated is not None
        return updated

    def delete_lesson(self, lesson_id: int) -> None:
        self.lesson_repo.delete_lesson(lesson_id)

    def export_lesson_to_csv(self, lesson_id: int, dest_path: Path) -> Path:
        vocab = self.lesson_repo.get_vocabulary(lesson_id)
        pairs = [(v.native_text, v.foreign_text) for v in vocab]
        return export_csv_file(dest_path, pairs, delimiter=";", include_bom=True)

    def list_accepted_answers(self, vocabulary_id: int) -> list[AcceptedAnswer]:
        return self.lesson_repo.list_accepted_answers(vocabulary_id)

    def add_accepted_answer(self, vocabulary_id: int, answer_text: str) -> AcceptedAnswer:
        return self.lesson_repo.add_accepted_answer(vocabulary_id, answer_text)

    def delete_accepted_answer(self, accepted_answer_id: int) -> None:
        self.lesson_repo.delete_accepted_answer(accepted_answer_id)

    def filter_and_sort_lessons(
        self,
        search_query: str = "",
        status_filter: str = "all",
        source_language_id: Optional[int] = None,
        target_language_id: Optional[int] = None,
        sort_by: str = "created_desc",
    ) -> list[LessonSummary]:
        """Filter and sort lessons according to all Section 11 criteria."""
        lessons = self.lesson_repo.list_summaries()

        q = search_query.strip().casefold()
        if q:
            lessons = [
                ls
                for ls in lessons
                if q in ls.name.casefold()
                or q in ls.header.casefold()
                or q in ls.source_language.name_pl.casefold()
                or q in ls.source_language.name_en.casefold()
                or q in ls.target_language.name_pl.casefold()
                or q in ls.target_language.name_en.casefold()
            ]

        if status_filter and status_filter != "all":
            lessons = [ls for ls in lessons if ls.status == status_filter]

        if source_language_id is not None:
            lessons = [ls for ls in lessons if ls.source_language.id == source_language_id]

        if target_language_id is not None:
            lessons = [ls for ls in lessons if ls.target_language.id == target_language_id]

        if sort_by == "created_desc":
            lessons.sort(key=lambda ls: (ls.created_at, ls.id), reverse=True)
        elif sort_by == "opened_desc":
            lessons.sort(
                key=lambda ls: (ls.last_opened_at or ls.last_activity_at or "", ls.created_at),
                reverse=True,
            )
        elif sort_by == "alpha_asc":
            lessons.sort(key=lambda ls: ls.name.casefold())
        elif sort_by == "alpha_desc":
            lessons.sort(key=lambda ls: ls.name.casefold(), reverse=True)
        elif sort_by == "words_desc":
            lessons.sort(key=lambda ls: (ls.word_count, ls.name.casefold()), reverse=True)
        elif sort_by == "progress_desc":
            def _overall_progress(ls: LessonSummary) -> float:
                if ls.status == STATUS_PASSED:
                    return 200.0
                return ls.learning_percent + (ls.current_exam_streak * 20.0 if ls.learning_completed else 0.0)

            lessons.sort(key=_overall_progress, reverse=True)

        return lessons
