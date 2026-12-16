"""Tests for Tests tab PracticeTestEngine (All words, Hardest words, Per-lesson)."""

from __future__ import annotations

import pytest

from novivoca.config.constants import STATUS_NOT_STARTED
from novivoca.core.container import AppContainer
from novivoca.core.practice_test_engine import (
    InsufficientWordsForTestError,
    MODE_ALL_WORDS,
    MODE_HARDEST_WORDS,
    lesson_mode_key,
)


def test_insufficient_words_raises_clear_error(app_container: AppContainer) -> None:
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    assert pl and en
    ls = app_container.lesson_service.create_lesson(
        "Tiny", "H", pl.id, en.id, [(f"S{i}", f"W{i}") for i in range(5)]
    )
    with pytest.raises(InsufficientWordsForTestError) as exc:
        app_container.practice_test_engine.generate_test(MODE_ALL_WORDS)
    assert exc.value.available == 5

    with pytest.raises(InsufficientWordsForTestError):
        app_container.practice_test_engine.generate_test(lesson_mode_key(ls.id))


def test_all_words_zero_overlap_and_preserves_official_5_plus_5_status(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    eng = app_container.practice_test_engine

    # Draw Test 1 (10 words) and submit
    t1 = eng.generate_test(MODE_ALL_WORDS)
    assert len(t1.questions) == 10
    ids1 = {q.vocabulary_id for q in t1.questions}
    assert len(ids1) == 10

    graded1 = eng.submit_test(
        t1,
        {q.question_order: q.expected_text.upper() + "!" for q in t1.questions},
        duration_seconds=35,
    )
    assert graded1.correct_count == 10 and graded1.wrong_count == 0

    # Official lesson status MUST stay not_started (practice tests never bypass Stage 1!)
    ls = app_container.lesson_repo.get_summary(sample_lesson_id)
    assert ls is not None and ls.status == STATUS_NOT_STARTED

    # Draw Test 2 -> MUST share ZERO words with Test 1 on 20-word pool!
    t2 = eng.generate_test(MODE_ALL_WORDS)
    ids2 = {q.vocabulary_id for q in t2.questions}
    assert ids1.isdisjoint(ids2)


def test_hardest_words_prioritizes_mistakes_and_supplements_cleanly(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    # Record mistakes on 3 words in Stage 1
    app_container.learning_engine.submit_answer(sample_lesson_id, "wrong1")
    app_container.learning_engine.submit_answer(sample_lesson_id, "Shares")
    app_container.learning_engine.submit_answer(sample_lesson_id, "wrong2")

    eng = app_container.practice_test_engine
    total_cnt, wrong_cnt = eng.get_overview_counts()
    assert total_cnt == 20 and wrong_cnt == 2

    test = eng.generate_test(MODE_HARDEST_WORDS)
    assert len(test.questions) == 10
    assert test.hardest_mistaken_count == 2
    assert test.hardest_supplemented is True
    prompts = {q.prompt_text for q in test.questions}
    # Both mistaken words MUST be included in the 10-question hardest test!
    assert "Akcje" in prompts and "Aktywa" in prompts


def test_per_lesson_practice_test_works_on_10_to_19_word_drafts(
    app_container: AppContainer,
) -> None:
    pl = app_container.language_repo.get_by_code("pl")
    de = app_container.language_repo.get_by_code("de")
    assert pl and de
    draft12 = app_container.lesson_service.create_lesson(
        "Mini German", "H", pl.id, de.id, [(f"Słowo {i}", f"Wort {i}") for i in range(12)]
    )
    assert draft12.is_draft is True

    test = app_container.practice_test_engine.generate_test(lesson_mode_key(draft12.id))
    assert len(test.questions) == 10
    assert all(q.lesson_id == draft12.id for q in test.questions)
