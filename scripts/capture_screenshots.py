"""Capture authentic high-DPI screenshots of the live NoviVoca PySide6 application.

Uses a temporary SQLite database populated solely with the public sample CSV
(examples/finance_vocabulary_sample.csv) so zero user data is ever touched or stored.
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from novivoca.config.constants import STAGE_EXAM, STAGE_LEARNING
from novivoca.core.container import AppContainer
from novivoca.core.csv_service import parse_csv_file
from novivoca.i18n.manager import TranslationManager
from novivoca.theme.manager import ThemeManager
from novivoca.ui.main_window import MainWindow

OUT_DIR = ROOT / "docs" / "screenshots"


def _pump(app: QApplication, rounds: int = 4) -> None:
    for _ in range(rounds):
        QCoreApplication.processEvents()


def _seed_showcase_db(c: AppContainer) -> tuple[int, int]:
    """Seed an isolated temporary DB using the public finance sample CSV for authentic UI screenshots."""
    pl = c.language_repo.get_by_code("pl")
    en = c.language_repo.get_by_code("en")
    de = c.language_repo.get_by_code("de")
    es = c.language_repo.get_by_code("es")
    assert pl and en and de and es

    sample_csv = parse_csv_file(ROOT / "examples" / "finance_vocabulary_sample.csv")
    assert sample_csv.is_valid

    # Lesson 1: Active Learning Mode in progress (18/25 mastered, currently at word 4/5)
    ls1 = c.lesson_service.create_lesson(
        "Finance & Investing — B2",
        "Vocabulary",
        pl.id,
        en.id,
        sample_csv.rows,
    )
    # Record realistic study time across the week so charts show authentic real data
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sample_secs = [1260, 1840, 920, 2150, 1480, 740, 1120]
    with c.db.transaction() as conn:
        for i, sec in enumerate(sample_secs):
            d_iso = (monday + timedelta(days=i)).isoformat()
            if d_iso <= today.isoformat():
                conn.execute(
                    """
                    INSERT INTO learning_sessions (lesson_id, stage, started_at, ended_at, active_seconds, study_date)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (ls1.id, STAGE_LEARNING, f"{d_iso}T10:00:00Z", f"{d_iso}T10:20:00Z", sec, d_iso),
                )

    # Progress Lesson 1 realistically through Stage 1 (master 14 words, some mistakes for hardest words)
    vocab1 = c.lesson_repo.get_vocabulary(ls1.id)
    for _ in range(95):
        st = c.learning_engine.get_state(ls1.id)
        if st.learning_completed or st.current_word is None:
            break
        w = st.current_word
        # Intentionally make a few realistic misses on harder finance terms
        if w.native_text in ("Płynność finansowa", "Zmienność rynku") and w.total_wrong < 2:
            c.learning_engine.submit_answer(ls1.id, "wrong")
        else:
            c.learning_engine.submit_answer(ls1.id, w.foreign_text)

    # Lesson 2: Completed Stage 1 + 3/5 consecutive 10/10 exams (Exam in progress!)
    de_words = [
        ("Dom", "das Haus"), ("Szkoła", "die Schule"), ("Praca", "die Arbeit"),
        ("Czas", "die Zeit"), ("Miasto", "die Stadt"), ("Książka", "das Buch"),
        ("Przyjaciel", "der Freund"), ("Rodzina", "die Familie"), ("Woda", "das Wasser"),
        ("Chleb", "das Brot"), ("Samochód", "das Auto"), ("Pociąg", "der Zug"),
        ("Droga", "der Weg"), ("Most", "die Brücke"), ("Jezioro", "der See"),
        ("Góra", "der Berg"), ("Las", "der Wald"), ("Pogoda", "das Wetter"),
        ("Słońce", "die Sonne"), ("Księżyc", "der Mond"),
    ]
    ls2 = c.lesson_service.create_lesson(
        "Deutsch Alltag — A2",
        "Wortschatz",
        pl.id,
        de.id,
        de_words,
    )
    while not c.learning_engine.get_state(ls2.id).learning_completed:
        w = c.learning_engine.get_state(ls2.id).current_word
        assert w is not None
        c.learning_engine.submit_answer(ls2.id, w.foreign_text)

    # Exam 1: 9/10 (realistic slip), Exams 2-4: 10/10 -> streak 3/5
    e1 = c.exam_engine.get_or_create_exam(ls2.id)
    ans1 = {q.id: q.expected_text for q in e1.questions}
    ans1[e1.questions[2].id] = "der Haus"
    c.exam_engine.submit_exam(e1.id, ans1, 68)
    for dur in (54, 49, 45):
        ex = c.exam_engine.get_or_create_exam(ls2.id)
        c.exam_engine.submit_exam(ex.id, {q.id: q.expected_text for q in ex.questions}, dur)

    # Lesson 3: Passed lesson (5+5 completed)
    es_words = [
        ("Kawa", "el café"), ("Herbata", "el té"), ("Mleko", "la leche"),
        ("Cukier", "el azúcar"), ("Sól", "la sal"), ("Jabłko", "la manzana"),
        ("Pomarańcza", "la naranja"), ("Ryba", "el pescado"), ("Ser", "el queso"),
        ("Zupa", "la sopa"), ("Stół", "la mesa"), ("Krzesło", "la silla"),
        ("Okno", "la ventana"), ("Drzwi", "la puerta"), ("Pokój", "la habitación"),
        ("Kuchnia", "la cocina"), ("Ogród", "el jardín"), ("Plaża", "la playa"),
        ("Morze", "el mar"), ("Niebo", "el cielo"),
    ]
    ls3 = c.lesson_service.create_lesson(
        "Español Diario — A1",
        "Vocabulario",
        pl.id,
        es.id,
        es_words,
    )
    while not c.learning_engine.get_state(ls3.id).learning_completed:
        w = c.learning_engine.get_state(ls3.id).current_word
        assert w is not None
        c.learning_engine.submit_answer(ls3.id, w.foreign_text)
    for dur in (52, 47, 44, 41, 39):
        ex = c.exam_engine.get_or_create_exam(ls3.id)
        c.exam_engine.submit_exam(ex.id, {q.id: q.expected_text for q in ex.questions}, dur)

    # Keep Lesson 1 as last active lesson for Home Continue card
    c.lesson_repo.touch_opened(ls1.id)
    return ls1.id, ls2.id


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)

    # Register Windows Segoe UI font faces explicitly so offscreen Qt renders crisp real glyphs
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for fname in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf", "segoeuii.ttf"):
        fp = win_fonts / fname
        if fp.exists():
            QFontDatabase.addApplicationFont(str(fp))
    app.setFont(QFont("Segoe UI", 10))

    with tempfile.TemporaryDirectory() as td:
        c = AppContainer(Path(td) / "showcase.db")
        ls1_id, ls2_id = _seed_showcase_db(c)

        i18n = TranslationManager(c.settings_repo)
        tm = ThemeManager(c.settings_repo)
        i18n.set_language("en")
        tm.set_mode("dark")

        win = MainWindow(c, i18n, tm)
        win.resize(1280, 820)
        win.show()
        _pump(app)

        def grab(filename: str) -> None:
            _pump(app, 6)
            pm = win.grab()
            pm.save(str(OUT_DIR / filename), "PNG")
            print("Saved:", filename)

        # 1. Home (Dark #080B10, English)
        win.switch_tab(win.TAB_HOME)
        grab("home_dark.png")

        # 2. Home (Light #FFFFFF, Polish — showcasing default Polish UI!)
        tm.set_mode("light")
        i18n.set_language("pl")
        win.switch_tab(win.TAB_HOME)
        grab("home_light_pl.png")

        # 2b. Tests tab (Dark #080B10, Polish — showing TEST - Wszystkie słówka, Najtrudniejsze, and lessons)
        tm.set_mode("dark")
        i18n.set_language("pl")
        win.switch_tab(win.TAB_TESTS)
        grab("tests_dark_pl.png")

        # 3. My Lessons (Dark, English — showing '?' help icon and side-by-side Repeat + Generate test on Passed card)
        tm.set_mode("dark")
        i18n.set_language("en")
        win.switch_tab(win.TAB_LESSONS)
        grab("lessons_dark.png")

        # 4. Stage 1 Learning Mode (Dark, English, with green correct feedback visible)
        win.open_learning_mode(ls1_id)
        st = c.learning_engine.get_state(ls1_id)
        if st.current_word:
            win.learning_view.answer_input.setText(st.current_word.foreign_text)
            win.learning_view._on_submit()
        grab("learning_dark.png")

        # 5. Stage 2 Exam Mode (Dark, English, 3/5 streak tracker + 10 questions)
        win.open_exam_mode(ls2_id)
        grab("exam_dark.png")

        # 6. Statistics Dashboard (Dark, English)
        win.switch_tab(win.TAB_STATISTICS)
        grab("statistics_dark.png")

        # 7. New Lesson Wizard Step 2 (Light, English, loaded with sample CSV)
        tm.set_mode("light")
        win.switch_tab(win.TAB_NEW_LESSON)
        win.new_lesson_view.s1_name_input.setText("Finance & Investing — B2")
        win.new_lesson_view._go_step2()
        win.new_lesson_view._set_input_method("csv")
        win.new_lesson_view._import_csv_path(str(ROOT / "examples" / "finance_vocabulary_sample.csv"))
        grab("wizard_csv_light.png")

        # 8. Settings (Dark, Polish) — display standard portable %LOCALAPPDATA% path in public docs screenshot
        tm.set_mode("dark")
        i18n.set_language("pl")
        win.switch_tab(win.TAB_SETTINGS)
        win.settings_view.db_path_val.setText(r"%LOCALAPPDATA%\NoviVoca\novivoca.db")
        grab("settings_dark_pl.png")

        win.close()
        c.close()


if __name__ == "__main__":
    main()
