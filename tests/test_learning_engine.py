"""Tests for Stage 1 (Learning Mode) 5-in-a-row rules (Section 17)."""

from __future__ import annotations

import pytest

from novivoca.config.constants import STATUS_EXAM, STATUS_LEARNING, STATUS_PASSED
from novivoca.core.container import AppContainer
from novivoca.core.learning_engine import LessonNotEligibleError


def test_draft_lesson_blocked_from_official_study(app_container: AppContainer) -> None:
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    assert pl and en
    draft = app_container.lesson_service.create_lesson(
        "Short Draft", "Header", pl.id, en.id, [(f"Słowo {i}", f"Word {i}") for i in range(19)]
    )
    assert draft.is_draft is True
    with pytest.raises(LessonNotEligibleError):
        app_container.learning_engine.get_state(draft.id)


def test_alphabetical_order_error_reset_to_start_and_single_word_counter_reset(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    engine = app_container.learning_engine
    st0 = engine.get_state(sample_lesson_id)
    assert st0.total_words == 20
    # Sample has 'Żaba' inserted FIRST in DB, yet alphabetical Polish order MUST place 'Akcje' first and 'Żaba' last!
    names = [w.native_text for w in st0.unmastered_words]
    assert names[0] == "Akcje"
    assert names[1] == "Aktywa"
    assert names[2] == "Bilans"
    assert names[-1] == "Żaba"
    assert st0.current_word is not None and st0.current_word.native_text == "Akcje"

    # Prompt example: A correct -> B correct -> C wrong => A=1/5, B=1/5, C=0/5, return to A!
    r_a = engine.submit_answer(sample_lesson_id, "Shares")
    assert r_a.is_correct is True
    assert r_a.new_consecutive == 1
    assert r_a.next_state.current_word is not None
    assert r_a.next_state.current_word.native_text == "Aktywa"

    r_b = engine.submit_answer(sample_lesson_id, "Assets")
    assert r_b.is_correct is True
    assert r_b.new_consecutive == 1
    assert r_b.next_state.current_word is not None
    assert r_b.next_state.current_word.native_text == "Bilans"

    r_c = engine.submit_answer(sample_lesson_id, "WRONG ANSWER")
    assert r_c.is_correct is False
    assert r_c.new_consecutive == 0
    assert r_c.reset_to_start is True
    # Returned to the very start of current unmastered list ('Akcje')!
    assert r_c.next_state.current_word is not None
    assert r_c.next_state.current_word.native_text == "Akcje"

    # Verify A and B KEPT their counters (1/5), while ONLY C was reset to 0/5!
    by_name = {w.native_text: w for w in r_c.next_state.unmastered_words}
    assert by_name["Akcje"].consecutive_correct == 1
    assert by_name["Aktywa"].consecutive_correct == 1
    assert by_name["Bilans"].consecutive_correct == 0


def test_word_graduation_at_5_and_stage1_completion_unlocks_stage2(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    engine = app_container.learning_engine
    # Answer 'Akcje' correctly 5 times across passes (using controlled mistake on 'Aktywa' to loop back to 'Akcje')
    for expected_streak in range(1, 5):
        st = engine.get_state(sample_lesson_id)
        assert st.current_word is not None and st.current_word.native_text == "Akcje"
        res = engine.submit_answer(sample_lesson_id, "Shares")
        assert res.is_correct and res.new_consecutive == expected_streak and not res.just_mastered
        # Miss next word ('Aktywa') to bounce back to 'Akcje'
        res_miss = engine.submit_answer(sample_lesson_id, "nope")
        assert res_miss.next_state.current_word is not None
        assert res_miss.next_state.current_word.native_text == "Akcje"

    # 5th consecutive correct answer on 'Akcje' -> mastered & removed from learning queue!
    res5 = engine.submit_answer(sample_lesson_id, "Shares")
    assert res5.is_correct is True
    assert res5.new_consecutive == 5
    assert res5.just_mastered is True
    assert res5.next_state.mastered_count == 1
    assert res5.next_state.remaining_count == 19
    assert all(w.native_text != "Akcje" for w in res5.next_state.unmastered_words)
    # Still exists in DB for future exams!
    assert len(app_container.lesson_repo.get_vocabulary(sample_lesson_id)) == 20

    # Now make a mistake on word #2 ('Bilans'): must return to FIRST remaining unmastered word ('Aktywa'), NOT 'Akcje'!
    assert res5.next_state.current_word is not None and res5.next_state.current_word.native_text == "Aktywa"
    engine.submit_answer(sample_lesson_id, "Assets")
    res_b_wrong = engine.submit_answer(sample_lesson_id, "bad")
    assert res_b_wrong.next_state.current_word is not None
    assert res_b_wrong.next_state.current_word.native_text == "Aktywa"

    # Complete all remaining 19 words to 5/5
    while True:
        st = engine.get_state(sample_lesson_id)
        if st.learning_completed:
            break
        assert st.current_word is not None
        res = engine.submit_answer(sample_lesson_id, st.current_word.foreign_text)
        if res.stage_completed:
            break

    final_state = engine.get_state(sample_lesson_id)
    assert final_state.learning_completed is True
    assert final_state.mastered_count == 20
    assert final_state.remaining_count == 0
    summary = app_container.lesson_repo.get_summary(sample_lesson_id)
    assert summary is not None
    assert summary.learning_completed is True
    assert summary.status == STATUS_EXAM


def test_practice_mode_on_passed_lesson_preserves_passed_status(
    app_container: AppContainer,
    sample_lesson_id: int,
) -> None:
    # Complete Stage 1 and mark passed via 5 exams
    engine = app_container.learning_engine
    while not engine.get_state(sample_lesson_id).learning_completed:
        w = engine.get_state(sample_lesson_id).current_word
        assert w is not None
        engine.submit_answer(sample_lesson_id, w.foreign_text)

    for _ in range(5):
        ex = app_container.exam_engine.get_or_create_exam(sample_lesson_id)
        app_container.exam_engine.submit_exam(
            ex.id, {q.id: q.expected_text for q in ex.questions}, duration_seconds=30
        )

    assert app_container.lesson_repo.get_summary(sample_lesson_id).status == STATUS_PASSED

    # Start non-destructive practice and intentionally answer wrong
    ps = engine.start_practice_session(sample_lesson_id)
    assert ps.is_practice_mode is True and ps.total_words == 20
    engine.submit_answer(sample_lesson_id, "wrong_on_purpose", practice_mode=True)

    summary = app_container.lesson_repo.get_summary(sample_lesson_id)
    assert summary is not None
    assert summary.status == STATUS_PASSED
    assert summary.mastered_count == 20
