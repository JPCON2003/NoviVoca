"""Tests for Stage 2 (Exam Mode) 10-word sampling, zero consecutive overlap, resume, and 5/5 streak."""

from __future__ import annotations

import pytest

from novivoca.config.constants import STATUS_EXAM, STATUS_PASSED
from novivoca.core.container import AppContainer
from novivoca.core.exam_engine import ExamNotUnlockedError


def _complete_stage1(c: AppContainer, lesson_id: int) -> None:
    while not c.learning_engine.get_state(lesson_id).learning_completed:
        w = c.learning_engine.get_state(lesson_id).current_word
        assert w is not None
        c.learning_engine.submit_answer(lesson_id, w.foreign_text)


def test_exam_locked_until_stage1_completed(app_container: AppContainer, sample_lesson_id: int) -> None:
    with pytest.raises(ExamNotUnlockedError):
        app_container.exam_engine.get_or_create_exam(sample_lesson_id)


def test_zero_overlap_across_consecutive_exams_and_reappearance_allowed_later(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    _complete_stage1(app_container, sample_lesson_id)

    prev_ids: set[int] = set()
    exam_sets: list[set[int]] = []

    for i in range(12):
        exam = app_container.exam_engine.get_or_create_exam(sample_lesson_id)
        assert len(exam.questions) == 10
        cur_ids = {q.vocabulary_id for q in exam.questions if q.vocabulary_id is not None}
        assert len(cur_ids) == 10  # 10 distinct words
        # Strictly ZERO overlap with immediately previous exam!
        assert cur_ids.isdisjoint(prev_ids), f"Overlap on exam {i + 1}: {cur_ids & prev_ids}"
        exam_sets.append(cur_ids)
        prev_ids = cur_ids

        app_container.exam_engine.submit_exam(
            exam.id,
            {q.id: q.expected_text for q in exam.questions},
            duration_seconds=25,
        )

    # On a 20-word lesson, exam 1 and exam 3 MUST overlap (proving earlier words can reappear!)
    assert len(exam_sets[0] & exam_sets[2]) == 10


def test_exact_prompt_streak_progression_and_passed_certification(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    """Reproduces exact table in Section 18: 10/10, 10/10, 9/10 (->0), then 5x 10/10 (->Passed)."""
    _complete_stage1(app_container, sample_lesson_id)
    ee = app_container.exam_engine

    # Exam 1: 10/10 -> streak 1/5
    e1 = ee.get_or_create_exam(sample_lesson_id)
    r1 = ee.submit_exam(e1.id, {q.id: q.expected_text for q in e1.questions}, 40)
    assert r1.exam.correct_count == 10 and r1.current_streak == 1 and r1.lesson_status == STATUS_EXAM

    # Exam 2: 10/10 -> streak 2/5
    e2 = ee.get_or_create_exam(sample_lesson_id)
    r2 = ee.submit_exam(e2.id, {q.id: q.expected_text for q in e2.questions}, 35)
    assert r2.exam.correct_count == 10 and r2.current_streak == 2 and r2.lesson_status == STATUS_EXAM

    # Exam 3: 9/10 -> streak resets to 0/5, Stage 1 stays completed!
    e3 = ee.get_or_create_exam(sample_lesson_id)
    ans3 = {q.id: q.expected_text for q in e3.questions}
    ans3[e3.questions[0].id] = "wrong_word"
    r3 = ee.submit_exam(e3.id, ans3, 50)
    assert r3.exam.correct_count == 9 and r3.exam.wrong_count == 1
    assert r3.current_streak == 0
    assert r3.longest_streak == 2
    assert r3.lesson_status == STATUS_EXAM
    assert app_container.lesson_repo.get_summary(sample_lesson_id).learning_completed is True

    # Exams 4..8: five consecutive 10/10 -> Passed on exam 8!
    for expected in range(1, 6):
        ex = ee.get_or_create_exam(sample_lesson_id)
        res = ee.submit_exam(ex.id, {q.id: q.expected_text for q in ex.questions}, 30)
        assert res.current_streak == expected
        if expected < 5:
            assert res.lesson_just_passed is False
            assert res.lesson_status == STATUS_EXAM
        else:
            assert res.lesson_just_passed is True
            assert res.lesson_status == STATUS_PASSED

    # Repeating an exam on an already-passed lesson with 8/10 MUST NOT revoke Passed status!
    ex_rep = ee.get_or_create_exam(sample_lesson_id)
    ans_rep = {q.id: q.expected_text for q in ex_rep.questions}
    ans_rep[ex_rep.questions[0].id] = ""
    ans_rep[ex_rep.questions[1].id] = "bad"
    r_rep = ee.submit_exam(ex_rep.id, ans_rep, 20)
    assert r_rep.exam.correct_count == 8
    assert r_rep.lesson_status == STATUS_PASSED
    assert app_container.lesson_repo.get_summary(sample_lesson_id).status == STATUS_PASSED


def test_in_progress_exam_resumes_with_saved_drafts(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    _complete_stage1(app_container, sample_lesson_id)
    ee = app_container.exam_engine

    e1 = ee.get_or_create_exam(sample_lesson_id)
    q_ids_1 = [q.vocabulary_id for q in e1.questions]
    ee.save_draft_answers(
        e1.id,
        {e1.questions[0].id: "draft one", e1.questions[1].id: "draft two"},
        elapsed_seconds=42,
    )

    # Calling get_or_create_exam again MUST return the exact same exam with saved draft answers!
    e_resumed = ee.get_or_create_exam(sample_lesson_id)
    assert e_resumed.id == e1.id
    assert [q.vocabulary_id for q in e_resumed.questions] == q_ids_1
    assert e_resumed.questions[0].user_answer == "draft one"
    assert e_resumed.questions[1].user_answer == "draft two"
    assert e_resumed.duration_seconds == 42
