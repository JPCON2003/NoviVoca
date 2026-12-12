"""End-to-end persistence tests simulating application restarts mid-learning and mid-exam."""

from __future__ import annotations

from pathlib import Path

from novivoca.core.container import AppContainer
from conftest import SAMPLE_20_WORDS


def test_full_restart_persistence_learning_and_exam(tmp_path: Path) -> None:
    db_path = tmp_path / "restart_e2e.db"

    # Session 1: Create lesson, learn 2 words partially, close app
    c1 = AppContainer(db_path)
    pl = c1.language_repo.get_by_code("pl")
    en = c1.language_repo.get_by_code("en")
    assert pl and en
    ls = c1.lesson_service.create_lesson("E2E Lesson", "Słownictwo", pl.id, en.id, SAMPLE_20_WORDS)
    c1.learning_engine.submit_answer(ls.id, "Shares")  # Akcje -> 1/5, next = Aktywa
    c1.learning_engine.submit_answer(ls.id, "Assets")  # Aktywa -> 1/5, next = Bilans
    c1.settings_repo.set("theme", "dark")
    c1.settings_repo.set("ui_language", "en")
    c1.close()

    # Session 2: Reopen app — MUST resume at exact word 'Bilans' with Akcje=1/5, Aktywa=1/5!
    c2 = AppContainer(db_path)
    assert c2.settings_repo.get("theme") == "dark"
    assert c2.settings_repo.get("ui_language") == "en"
    st2 = c2.learning_engine.get_state(ls.id)
    assert st2.current_word is not None and st2.current_word.native_text == "Bilans"
    by_nat = {w.native_text: w for w in st2.unmastered_words}
    assert by_nat["Akcje"].consecutive_correct == 1
    assert by_nat["Aktywa"].consecutive_correct == 1

    # Complete Stage 1, complete Exam 1 (10/10), start Exam 2 and type partial answers, then close!
    while not c2.learning_engine.get_state(ls.id).learning_completed:
        w = c2.learning_engine.get_state(ls.id).current_word
        assert w is not None
        c2.learning_engine.submit_answer(ls.id, w.foreign_text)

    ex1 = c2.exam_engine.get_or_create_exam(ls.id)
    ex1_vocab_ids = {q.vocabulary_id for q in ex1.questions}
    c2.exam_engine.submit_exam(ex1.id, {q.id: q.expected_text for q in ex1.questions}, 30)

    ex2 = c2.exam_engine.get_or_create_exam(ls.id)
    ex2_vocab_ids = [q.vocabulary_id for q in ex2.questions]
    assert set(ex2_vocab_ids).isdisjoint(ex1_vocab_ids)
    c2.exam_engine.save_draft_answers(ex2.id, {ex2.questions[0].id: "partial answer"}, 17)
    c2.close()

    # Session 3: Reopen app — MUST resume Exam 2 with identical questions & saved draft + streak=1!
    c3 = AppContainer(db_path)
    summary3 = c3.lesson_repo.get_summary(ls.id)
    assert summary3 is not None
    assert summary3.current_exam_streak == 1
    assert summary3.has_in_progress_exam is True

    ex2_resumed = c3.exam_engine.get_or_create_exam(ls.id)
    assert ex2_resumed.id == ex2.id
    assert [q.vocabulary_id for q in ex2_resumed.questions] == ex2_vocab_ids
    assert ex2_resumed.questions[0].user_answer == "partial answer"
    assert ex2_resumed.duration_seconds == 17
    c3.close()
