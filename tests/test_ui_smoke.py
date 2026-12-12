"""PySide6 / pytest-qt UI integration tests covering navigation, live i18n, themes, wizard, and 5+5 flows."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt

from novivoca.config.constants import CSV_HEADERS, DARK_LOGO_BASE_HEX
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager
from novivoca.theme.manager import ThemeManager
from novivoca.ui.main_window import MainWindow


def test_mainwindow_navigation_live_i18n_and_dark_theme(qtbot, tmp_path: Path) -> None:
    c = AppContainer(tmp_path / "ui_nav.db")
    i18n = TranslationManager(c.settings_repo)
    tm = ThemeManager(c.settings_repo)
    tm.apply()

    win = MainWindow(c, i18n, tm)
    qtbot.addWidget(win)
    win.show()

    # Opens on Home tab by default with Polish UI and exact 5 sidebar tabs + v1.0.0
    assert win.stack.currentWidget() is win.home_view
    assert len(win._nav_buttons) == 5
    assert win.version_lbl.text() == "v1.0.0"
    assert "Start" in win._nav_buttons[win.TAB_HOME].text()

    # Live switch to English without restart
    i18n.set_language("en")
    assert "Home" in win._nav_buttons[win.TAB_HOME].text()
    assert "My lessons" in win._nav_buttons[win.TAB_LESSONS].text()
    assert "New lesson" in win._nav_buttons[win.TAB_NEW_LESSON].text()
    assert "Statistics" in win._nav_buttons[win.TAB_STATISTICS].text()
    assert "Settings" in win._nav_buttons[win.TAB_SETTINGS].text()

    # CSV table headers MUST remain exact lowercase English in both PL and EN!
    for lang in ("pl", "en"):
        i18n.set_language(lang)
        tbl = win.new_lesson_view.vocab_table
        headers = tuple(tbl.horizontalHeaderItem(col).text() for col in range(3))
        assert headers == CSV_HEADERS

    # Live switch to Dark theme uses exact #080B10 from official dark logotype
    tm.set_mode("dark")
    assert tm.palette.is_dark is True
    assert tm.palette.bg_base == DARK_LOGO_BASE_HEX == "#080B10"

    # Switch through every main tab cleanly
    for tab in (win.TAB_LESSONS, win.TAB_NEW_LESSON, win.TAB_STATISTICS, win.TAB_SETTINGS, win.TAB_HOME):
        win.switch_tab(tab)

    win.close()
    c.close()


def test_ui_wizard_learning_and_exam_flow(qtbot, tmp_path: Path) -> None:
    c = AppContainer(tmp_path / "ui_flow.db")
    i18n = TranslationManager(c.settings_repo)
    tm = ThemeManager(c.settings_repo)
    tm.apply()

    win = MainWindow(c, i18n, tm)
    qtbot.addWidget(win)
    win.show()

    # Step 1 -> 2 -> 3 of New Lesson Wizard
    win.switch_tab(win.TAB_NEW_LESSON)
    wiz = win.new_lesson_view
    wiz.s1_name_input.setText("UI Finance Test")
    wiz._go_step2()
    assert wiz.stack.currentIndex() == 1

    # Import sample 25-word CSV directly into wizard
    sample_csv = Path(__file__).resolve().parents[1] / "examples" / "finance_vocabulary_sample.csv"
    wiz._import_csv_path(str(sample_csv))
    assert wiz.vocab_table.rowCount() == 25

    wiz._go_step3()
    assert wiz.stack.currentIndex() == 2
    wiz._create_lesson()

    lessons = c.lesson_repo.list_summaries()
    assert len(lessons) == 1
    lesson_id = lessons[0].id
    assert lessons[0].word_count == 25

    # Open Stage 1 Learning View & submit correct + wrong answer via keyboard Enter
    win.open_learning_mode(lesson_id)
    assert win.stack.currentWidget() is win.learning_view
    assert win.learning_view.word_lbl.text() == "Akcje"

    win.learning_view.answer_input.setText("Shares")
    qtbot.keyClick(win.learning_view.answer_input, Qt.Key.Key_Return)
    assert win.learning_view.answer_input.text() == ""
    assert win.learning_view.feedback_banner.isVisible() is True
    assert win.learning_view.word_lbl.text() == "Aktywa"

    win.learning_view.answer_input.setText("wrong")
    qtbot.keyClick(win.learning_view.answer_input, Qt.Key.Key_Return)
    # Wrong answer returns immediately to start of list ('Akcje')
    assert win.learning_view.word_lbl.text() == "Akcje"

    # Complete Stage 1 programmatically and open Exam View
    while not c.learning_engine.get_state(lesson_id).learning_completed:
        w = c.learning_engine.get_state(lesson_id).current_word
        assert w is not None
        c.learning_engine.submit_answer(lesson_id, w.foreign_text)

    win.open_exam_mode(lesson_id)
    assert win.stack.currentWidget() is win.exam_view
    assert len(win.exam_view._answer_inputs) == 10

    # Fill all 10 answers perfectly and submit
    assert win.exam_view._exam is not None
    q_expected = {q.id: q.expected_text for q in win.exam_view._exam.questions}
    for qid, edit in win.exam_view._answer_inputs:
        edit.setText(q_expected[qid])
    win.exam_view._on_submit_exam()

    assert win.exam_view.mode_stack.currentIndex() == 1
    assert c.lesson_repo.get_summary(lesson_id).current_exam_streak == 1

    # Verify Statistics reflects real data without crashing
    win.switch_tab(win.TAB_STATISTICS)
    assert win.statistics_view.history_table.rowCount() == 1

    win.close()
    c.close()
