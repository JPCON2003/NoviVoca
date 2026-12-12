"""Tests for Statistics calculations, zero-division safety, filtering, and non-merged hardest words."""

from __future__ import annotations

from novivoca.config.constants import STAGE_EXAM, STAGE_LEARNING
from novivoca.core.container import AppContainer
from novivoca.core.stats_service import StatsFilter


def test_empty_database_statistics_are_zero_safe(app_container: AppContainer) -> None:
    home = app_container.stats_service.get_home_snapshot()
    assert home.total_lessons == 0
    assert home.total_words == 0
    assert home.overall_accuracy_percent == 0.0
    assert home.weekly_active_seconds == 0
    assert len(home.weekly_daily_study) == 7

    stats = app_container.stats_service.get_statistics()
    assert stats.total_active_seconds == 0
    assert stats.total_answers == 0
    assert stats.accuracy_percent == 0.0
    assert stats.average_exam_score == 0.0
    assert stats.completed_exams == 0
    assert stats.active_days == 0
    assert stats.hardest_words == []
    assert stats.exam_history == []


def test_statistics_filters_and_hardest_words_do_not_merge_across_lessons(
    app_container: AppContainer,
) -> None:
    pl = app_container.language_repo.get_by_code("pl")
    en = app_container.language_repo.get_by_code("en")
    de = app_container.language_repo.get_by_code("de")
    assert pl and en and de

    # Two lessons containing identical source word "Dom" in DIFFERENT lessons / languages
    words_en = [("Dom", "House")] + [(f"SłowoE{i}", f"WordE{i}") for i in range(19)]
    words_de = [("Dom", "Haus")] + [(f"SłowoD{i}", f"WordD{i}") for i in range(19)]

    ls_en = app_container.lesson_service.create_lesson("English Basics", "H", pl.id, en.id, words_en)
    ls_de = app_container.lesson_service.create_lesson("German Basics", "H", pl.id, de.id, words_de)

    # Active study session time recorded
    sid = app_container.stats_service.start_study_session(ls_en.id, STAGE_LEARNING)
    app_container.stats_service.add_active_seconds(sid, 125)
    app_container.stats_service.end_study_session(sid)

    # Miss "Dom" twice in English lesson and once in German lesson
    app_container.learning_engine.submit_answer(ls_en.id, "wrong1")
    app_container.learning_engine.submit_answer(ls_en.id, "wrong2")
    app_container.learning_engine.submit_answer(ls_en.id, "House")
    app_container.learning_engine.submit_answer(ls_de.id, "wrong_de")

    all_stats = app_container.stats_service.get_statistics()
    assert all_stats.total_active_seconds == 125
    assert all_stats.total_answers == 4
    assert all_stats.correct_answers == 1
    assert all_stats.wrong_answers == 3
    assert all_stats.accuracy_percent == 25.0

    # Hardest words MUST keep the two "Dom" entries strictly separate!
    dom_entries = [hw for hw in all_stats.hardest_words if hw.native_text == "Dom"]
    assert len(dom_entries) == 2
    by_lesson = {hw.lesson_name: hw for hw in dom_entries}
    assert by_lesson["English Basics"].wrong_count == 2
    assert by_lesson["English Basics"].correct_count == 1
    assert by_lesson["German Basics"].wrong_count == 1
    assert by_lesson["German Basics"].correct_count == 0

    # Target language filter isolates German only
    de_stats = app_container.stats_service.get_statistics(StatsFilter(target_language_id=de.id))
    assert de_stats.total_lessons == 1
    assert de_stats.total_answers == 1
    assert de_stats.wrong_answers == 1

    # Stage filter ('exam') isolates exam answers only (0 here)
    exam_only = app_container.stats_service.get_statistics(StatsFilter(stage=STAGE_EXAM))
    assert exam_only.total_answers == 0
    assert exam_only.total_active_seconds == 0
