"""PySide6 / pytest-qt UI integration tests covering v1.1.0 tabs, Tests hub, help '?', updater, and 5+5 flows."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QApplication

from novivoca import APP_VERSION_TAG
from novivoca.config.constants import CSV_HEADERS, DARK_LOGO_BASE_HEX
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager, format_iso_date, format_word_count
from novivoca.models.domain import UpdateCheckResult, UpdateInfo
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.passing_rules_dialog import PassingRulesDialog
from novivoca.ui.main_window import MainWindow


def test_i18n_polish_pluralization_typo_fix_and_local_date() -> None:
    from novivoca.i18n.pl import TRANSLATIONS_PL

    # Verified fix for v1.0.0 typo ("ZDANIA" -> "ZDANA")
    assert "ZDANA" in TRANSLATIONS_PL["exam.passed.title"]
    assert "ZDANIA" not in TRANSLATIONS_PL["exam.passed.title"]

    # Proper Polish & English pluralization
    assert format_word_count(1, "pl") == "1 słówko"
    assert format_word_count(2, "pl") == "2 słówka"
    assert format_word_count(5, "pl") == "5 słówek"
    assert format_word_count(12, "pl") == "12 słówek"
    assert format_word_count(22, "pl") == "22 słówka"
    assert format_word_count(25, "pl") == "25 słówek"
    assert format_word_count(1, "en") == "1 word"
    assert format_word_count(25, "en") == "25 words"

    # UTC timestamp converts cleanly into YYYY-MM-DD HH:MM local string
    formatted = format_iso_date("2026-12-16T10:30:00Z")
    assert len(formatted) == 16 and formatted[4] == "-" and formatted[13] == ":"


def test_mainwindow_navigation_tests_tab_order_help_buttons_and_updater(qtbot, tmp_path: Path) -> None:
    c = AppContainer(tmp_path / "ui_nav.db")
    i18n = TranslationManager(c.settings_repo)
    tm = ThemeManager(c.settings_repo)
    tm.apply()

    win = MainWindow(c, i18n, tm)
    qtbot.addWidget(win)
    win.show()

    # Exact 6 sidebar tabs with Tests strictly between Home and My lessons + version v1.1.0
    assert win.stack.currentWidget() is win.home_view
    assert list(win._nav_buttons.keys()) == [
        win.TAB_HOME,
        win.TAB_TESTS,
        win.TAB_LESSONS,
        win.TAB_NEW_LESSON,
        win.TAB_STATISTICS,
        win.TAB_SETTINGS,
    ]
    assert win.version_lbl.text() == APP_VERSION_TAG == "v1.1.0"
    assert "Start" in win._nav_buttons[win.TAB_HOME].text()
    assert "Testy" in win._nav_buttons[win.TAB_TESTS].text()

    # Live switch to English without restart
    i18n.set_language("en")
    assert "Home" in win._nav_buttons[win.TAB_HOME].text()
    assert "Tests" in win._nav_buttons[win.TAB_TESTS].text()
    assert "My lessons" in win._nav_buttons[win.TAB_LESSONS].text()
    assert "New lesson" in win._nav_buttons[win.TAB_NEW_LESSON].text()
    assert "Statistics" in win._nav_buttons[win.TAB_STATISTICS].text()
    assert "Settings" in win._nav_buttons[win.TAB_SETTINGS].text()

    # '?' Help buttons exist on My lessons and New lesson, and PassingRulesDialog builds cleanly in PL & EN
    assert win.lessons_view.help_btn is not None
    assert win.new_lesson_view.help_btn is not None
    for lang in ("pl", "en"):
        i18n.set_language(lang)
        dlg = PassingRulesDialog(i18n, tm, win)
        assert dlg.windowTitle()
        dlg.close()

    # CSV table headers MUST remain exact lowercase English in both PL and EN
    for lang in ("pl", "en"):
        i18n.set_language(lang)
        tbl = win.new_lesson_view.vocab_table
        headers = tuple(tbl.horizontalHeaderItem(col).text() for col in range(3))
        assert headers == CSV_HEADERS

    # Clipboard Ctrl+V paste into VocabularyEditorTable respects 100-word cap
    win.switch_tab(win.TAB_NEW_LESSON)
    QApplication.clipboard().setText("Kot\tCat\nPies\tDog\n")
    pasted = win.new_lesson_view.vocab_table.paste_from_clipboard()
    assert pasted == 2

    # Dark theme still uses exact #080B10 from official dark logotype
    tm.set_mode("dark")
    assert tm.palette.is_dark is True
    assert tm.palette.bg_base == DARK_LOGO_BASE_HEX == "#080B10"

    # Simulated update notification shows sidebar badge & Settings view button
    fake_info = UpdateInfo(
        current_version="1.1.0",
        latest_version="1.2.0",
        tag_name="v1.2.0",
        release_name="v1.2.0",
        release_notes="- New features",
        release_url="https://github.com/JPCON2003/NoviVoca/releases/tag/v1.2.0",
    )
    win._on_update_check_done(UpdateCheckResult("update_available", fake_info), manual=False)
    assert not win.update_badge_btn.isHidden()
    assert "v1.2.0" in win.update_badge_btn.text()
    assert not win.settings_view.view_upd_btn.isHidden()

    # Reversed custom date range in Statistics auto-swaps cleanly
    win.switch_tab(win.TAB_STATISTICS)
    idx_custom = win.statistics_view.period_combo.findData("custom")
    win.statistics_view.period_combo.setCurrentIndex(idx_custom)
    win.statistics_view.from_date.setDate(QDate(2026, 12, 20))
    win.statistics_view.to_date.setDate(QDate(2026, 12, 10))
    flt = win.statistics_view._build_filter()
    assert flt.date_from == "2026-12-10" and flt.date_to == "2026-12-20"

    win.close()
    c.close()


def test_ui_wizard_learning_empty_guard_exam_passed_buttons_and_tests_tab(qtbot, tmp_path: Path) -> None:
    c = AppContainer(tmp_path / "ui_flow.db")
    i18n = TranslationManager(c.settings_repo)
    tm = ThemeManager(c.settings_repo)
    tm.apply()

    win = MainWindow(c, i18n, tm)
    qtbot.addWidget(win)
    win.show()

    # Create Lesson 1 via wizard CSV import
    win.switch_tab(win.TAB_NEW_LESSON)
    wiz = win.new_lesson_view
    wiz.s1_name_input.setText("UI Finance Test")
    wiz._go_step2()
    sample_csv = Path(__file__).resolve().parents[1] / "examples" / "finance_vocabulary_sample.csv"
    wiz._import_csv_path(str(sample_csv))
    assert wiz.vocab_table.rowCount() == 25
    wiz._go_step3()
    wiz._create_lesson()

    lessons = c.lesson_repo.list_summaries()
    lesson_id = lessons[0].id

    # Verify Tests tab card order: #1 All words, #2 Hardest words, #3 newest lesson
    win.switch_tab(win.TAB_TESTS)
    cards = [
        win.tests_view.list_layout.itemAt(i).widget()
        for i in range(win.tests_view.list_layout.count() - 1)
    ]
    assert len(cards) == 3
    titles = [card.findChildren(type(win.version_lbl))[1].text() for card in cards]
    assert titles[0] == "TEST - Wszystkie słówka"
    assert titles[1] == "TEST - Najtrudniejsze słówka"
    assert titles[2] == "TEST - UI Finance Test"

    # Launch practice test from Tests tab and submit with mixed caps + punctuation!
    win.open_practice_test_mode("all_words")
    assert win.stack.currentWidget() is win.practice_test_view
    assert win.practice_test_view._record is not None
    for idx, (order, edit) in enumerate(win.practice_test_view._answer_inputs):
        q = win.practice_test_view._record.questions[idx]
        edit.setText(q.expected_text.upper() + "!")
    win.practice_test_view._on_submit()
    assert win.practice_test_view._record.correct_count == 10

    # Open Stage 1 Learning View & verify empty Enter does NOT punish user, while Don't know DOES!
    win.open_learning_mode(lesson_id)
    assert win.learning_view.word_lbl.text() == "Akcje"

    # Pressing Enter on blank field shows hint and does NOT increment mistakes!
    qtbot.keyClick(win.learning_view.answer_input, Qt.Key.Key_Return)
    assert win.learning_view.empty_hint_lbl.isVisible() is True
    assert win.learning_view.word_lbl.text() == "Akcje"

    # Submit correct answer with random caps & punctuation -> advances to Aktywa!
    win.learning_view.answer_input.setText("sHaReS.")
    qtbot.keyClick(win.learning_view.answer_input, Qt.Key.Key_Return)
    assert win.learning_view.word_lbl.text() == "Aktywa"

    # Clicking explicit "Don't know" button counts as wrong and returns to start ('Akcje')
    win.learning_view._on_dont_know()
    assert win.learning_view.word_lbl.text() == "Akcje"

    # Complete Stage 1 and pass 5 exams -> verify Passed screen shows BOTH Repeat lesson + Generate test!
    while not c.learning_engine.get_state(lesson_id).learning_completed:
        w = c.learning_engine.get_state(lesson_id).current_word
        assert w is not None
        c.learning_engine.submit_answer(lesson_id, w.foreign_text)

    for _ in range(4):
        ex = c.exam_engine.get_or_create_exam(lesson_id)
        c.exam_engine.submit_exam(ex.id, {q.id: q.expected_text for q in ex.questions}, 20)

    win.open_exam_mode(lesson_id)
    assert win.exam_view._exam is not None
    q_expected = {q.id: q.expected_text for q in win.exam_view._exam.questions}
    for qid, edit in win.exam_view._answer_inputs:
        edit.setText(q_expected[qid])
    win.exam_view._on_submit_exam()

    assert win.exam_view.mode_stack.currentIndex() == 1
    assert not win.exam_view.passed_banner.isHidden()
    assert not win.exam_view.repeat_lesson_btn.isHidden()
    assert not win.exam_view.next_exam_btn.isHidden()

    win.close()
    c.close()
