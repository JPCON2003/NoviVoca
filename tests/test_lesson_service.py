"""Tests for Lesson CRUD, Section 24 edit consequences, reset, delete, filter/sort, and CSV export."""

from __future__ import annotations

from pathlib import Path

import pytest

from novivoca.config.constants import STATUS_LEARNING, STATUS_NOT_STARTED, STATUS_PASSED
from novivoca.core.container import AppContainer
from novivoca.core.csv_service import parse_csv_file
from novivoca.core.lesson_service import EditedWordEntry, LessonValidationError


def _pass_lesson(c: AppContainer, lesson_id: int) -> None:
    while not c.learning_engine.get_state(lesson_id).learning_completed:
        w = c.learning_engine.get_state(lesson_id).current_word
        assert w is not None
        c.learning_engine.submit_answer(lesson_id, w.foreign_text)
    for _ in range(5):
        ex = c.exam_engine.get_or_create_exam(lesson_id)
        c.exam_engine.submit_exam(ex.id, {q.id: q.expected_text for q in ex.questions}, 20)


def test_lesson_validation_rejects_same_lang_and_over_100(app_container: AppContainer) -> None:
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    assert pl and en

    with pytest.raises(LessonValidationError):
        app_container.lesson_service.create_lesson("Same", "H", pl.id, pl.id, [("A", "B")])

    with pytest.raises(LessonValidationError):
        app_container.lesson_service.create_lesson(
            "Too many", "H", pl.id, en.id, [(f"W{i}", f"T{i}") for i in range(101)]
        )


def test_metadata_only_edit_preserves_all_progress(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    _pass_lesson(app_container, sample_lesson_id)
    vocab = app_container.lesson_repo.get_vocabulary(sample_lesson_id)
    entries = [EditedWordEntry(v.id, v.native_text, v.foreign_text) for v in vocab]

    updated, impact = app_container.lesson_service.update_lesson(
        sample_lesson_id, "Renamed Lesson", "New Header", entries
    )
    assert impact.metadata_only is True
    assert updated.name == "Renamed Lesson"
    assert updated.header == "New Header"
    assert updated.status == STATUS_PASSED
    assert updated.mastered_count == 20
    assert updated.current_exam_streak == 5


def test_word_edit_resets_only_changed_word_locks_exam_and_keeps_history(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    _pass_lesson(app_container, sample_lesson_id)
    stats_before = app_container.stats_service.get_statistics()
    assert stats_before.completed_exams == 5
    assert stats_before.total_answers > 100

    vocab = app_container.lesson_repo.get_vocabulary(sample_lesson_id)
    entries = [EditedWordEntry(v.id, v.native_text, v.foreign_text) for v in vocab]
    # Modify ONLY the first word's translation
    changed_id = vocab[0].id
    entries[0] = EditedWordEntry(changed_id, vocab[0].native_text, "Updated Translation")

    updated, impact = app_container.lesson_service.update_lesson(
        sample_lesson_id, "Finanse i Natura", "Słownictwo", entries
    )
    assert impact.metadata_only is False
    assert impact.modified_word_ids == [changed_id]
    assert updated.mastered_count == 19  # 19 unchanged words KEPT mastery!
    assert updated.learning_completed is False
    assert updated.current_exam_streak == 0
    assert updated.status == STATUS_LEARNING

    # Historical statistics & exams MUST be preserved!
    stats_after = app_container.stats_service.get_statistics()
    assert stats_after.completed_exams == 5
    assert stats_after.total_answers == stats_before.total_answers


def test_reset_delete_export_and_filters(
    app_container: AppContainer,
    sample_lesson_id: int,
    tmp_path: Path,
) -> None:
    _pass_lesson(app_container, sample_lesson_id)

    # Export CSV & verify strict format round-trip
    out_csv = tmp_path / "exported.csv"
    app_container.lesson_service.export_lesson_to_csv(sample_lesson_id, out_csv)
    parsed = parse_csv_file(out_csv)
    assert parsed.is_valid and len(parsed.rows) == 20

    # Reset progress
    reset_ls = app_container.lesson_service.reset_progress(sample_lesson_id)
    assert reset_ls.status == STATUS_NOT_STARTED
    assert reset_ls.mastered_count == 0
    assert reset_ls.current_exam_streak == 0
    assert reset_ls.learning_completed is False

    # Filter & sort
    pl = app_container.language_repo.get_by_code("pl")
    de = app_container.language_repo.get_by_code("de")
    assert pl and de
    ls2 = app_container.lesson_service.create_lesson("Alpha German", "H", pl.id, de.id, [("Dom", "Haus")])

    alpha = app_container.lesson_service.filter_and_sort_lessons(sort_by="alpha_asc")
    assert [l.name for l in alpha] == ["Alpha German", "Finanse i Natura"]

    only_de = app_container.lesson_service.filter_and_sort_lessons(target_language_id=de.id)
    assert len(only_de) == 1 and only_de[0].id == ls2.id

    # Delete lesson
    app_container.lesson_service.delete_lesson(ls2.id)
    assert app_container.lesson_repo.get_summary(ls2.id) is None
