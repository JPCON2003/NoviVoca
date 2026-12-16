"""Interactive 10-word Practice Test Runner for Tests tab (All words, Hardest words, Per-lesson)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novivoca.core.container import AppContainer
from novivoca.core.languages import detect_rtl_text
from novivoca.core.practice_test_engine import MODE_ALL_WORDS, MODE_HARDEST_WORDS
from novivoca.i18n.manager import TranslationManager, format_duration
from novivoca.models.domain import PracticeTestRecord
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import show_confirm_dialog
from novivoca.ui.icons import icon_size, make_icon
from novivoca.ui.widgets.cards import MetricCard, SectionCard


class PracticeTestView(QWidget):
    """Runs 10-word randomized practice tests launched from the Tests tab."""

    back_requested = Signal()
    activity_ping = Signal()
    progress_updated = Signal()

    def __init__(
        self,
        container: AppContainer,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._container = container
        self._i18n = i18n
        self._theme = theme_manager

        self._mode_key: str | None = None
        self._record: PracticeTestRecord | None = None
        self._elapsed_seconds = 0
        self._timer_paused = False
        self._answer_inputs: list[tuple[int, QLineEdit]] = []

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._on_clock_tick)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        page = QWidget()
        page.setObjectName("PageContainer")
        scroll.setWidget(page)

        root = QVBoxLayout(page)
        root.setContentsMargins(32, 24, 32, 32)
        root.setSpacing(18)

        # Top Bar
        top_row = QHBoxLayout()
        self.back_btn = QPushButton()
        self.back_btn.setProperty("role", "ghost")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self._on_back)

        self.filled_lbl = QLabel()
        self.filled_lbl.setProperty("role", "badge")
        self.filled_lbl.setProperty("badge", "learning_in_progress")

        self.clock_lbl = QLabel("00:00")
        self.clock_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700; padding: 0 8px;")

        self.stage_badge = QLabel()
        self.stage_badge.setProperty("role", "badge")
        self.stage_badge.setProperty("badge", "exam_in_progress")

        top_row.addWidget(self.back_btn)
        top_row.addStretch(1)
        top_row.addWidget(self.filled_lbl)
        top_row.addWidget(self.clock_lbl)
        top_row.addWidget(self.stage_badge)
        root.addLayout(top_row)

        # Title + subtitle (unified 4px spacing)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.test_title_lbl = QLabel()
        self.test_title_lbl.setProperty("role", "page_title")
        self.test_sub_lbl = QLabel()
        self.test_sub_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.test_title_lbl)
        title_col.addWidget(self.test_sub_lbl)
        root.addLayout(title_col)

        self.mode_stack = QStackedWidget()
        root.addWidget(self.mode_stack, 1)

        self._build_taking_panel()
        self._build_results_panel()

        self._i18n.language_changed.connect(self._refresh_ui)
        self._theme.theme_changed.connect(self._apply_theme)
        self._apply_theme()

    def _build_taking_panel(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        self.info_banner = QFrame()
        self.info_banner.setProperty("role", "banner_info")
        self.info_banner.setVisible(False)
        ib_l = QHBoxLayout(self.info_banner)
        ib_l.setContentsMargins(14, 10, 14, 10)
        self.info_banner_lbl = QLabel()
        self.info_banner_lbl.setWordWrap(True)
        ib_l.addWidget(self.info_banner_lbl)
        lay.addWidget(self.info_banner)

        self.instructions_lbl = QLabel()
        self.instructions_lbl.setProperty("role", "muted")
        self.instructions_lbl.setWordWrap(True)
        lay.addWidget(self.instructions_lbl)

        self.questions_card = SectionCard()
        self.questions_layout = QVBoxLayout()
        self.questions_layout.setSpacing(10)
        self.questions_card.body_layout.addLayout(self.questions_layout)
        lay.addWidget(self.questions_card)

        submit_row = QHBoxLayout()
        submit_row.addStretch(1)
        self.submit_btn = QPushButton()
        self.submit_btn.setProperty("role", "primary")
        self.submit_btn.setMinimumHeight(44)
        self.submit_btn.setMinimumWidth(220)
        self.submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit_btn.clicked.connect(self._on_submit)
        submit_row.addWidget(self.submit_btn)
        lay.addLayout(submit_row)

        self.mode_stack.addWidget(w)

    def _build_results_panel(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        self.result_banner = QFrame()
        self.result_banner.setProperty("role", "banner_success")
        rb_l = QVBoxLayout(self.result_banner)
        rb_l.setContentsMargins(16, 12, 16, 12)
        rb_l.setSpacing(4)
        self.result_banner_lbl = QLabel()
        self.result_banner_lbl.setWordWrap(True)
        self.result_banner_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        self.result_note_lbl = QLabel()
        self.result_note_lbl.setProperty("role", "muted")
        self.result_note_lbl.setWordWrap(True)
        rb_l.addWidget(self.result_banner_lbl)
        rb_l.addWidget(self.result_note_lbl)
        lay.addWidget(self.result_banner)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.res_score_card = MetricCard()
        self.res_pct_card = MetricCard()
        self.res_ok_card = MetricCard()
        self.res_err_card = MetricCard()
        self.res_time_card = MetricCard()
        for c in (
            self.res_score_card,
            self.res_pct_card,
            self.res_ok_card,
            self.res_err_card,
            self.res_time_card,
        ):
            kpi_row.addWidget(c, 1)
        lay.addLayout(kpi_row)

        self.results_table = QTableWidget(0, 5)
        self.results_table.verticalHeader().setVisible(False)
        self.results_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setMinimumHeight(370)
        hdr = self.results_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.results_table.setColumnWidth(0, 44)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.results_table.setColumnWidth(4, 110)
        lay.addWidget(self.results_table)

        act_row = QHBoxLayout()
        self.res_back_btn = QPushButton()
        self.res_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.res_back_btn.clicked.connect(self._on_back)

        self.next_btn = QPushButton()
        self.next_btn.setProperty("role", "primary")
        self.next_btn.setMinimumHeight(42)
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.clicked.connect(self._on_generate_next)

        act_row.addWidget(self.res_back_btn)
        act_row.addStretch(1)
        act_row.addWidget(self.next_btn)
        lay.addLayout(act_row)

        self.mode_stack.addWidget(w)

    def load_mode(self, mode_key: str) -> PracticeTestRecord:
        self._mode_key = mode_key
        self._record = self._container.practice_test_engine.generate_test(mode_key)
        self._elapsed_seconds = 0
        self._timer_paused = False
        self._populate_questions()
        self.mode_stack.setCurrentIndex(0)
        self._clock_timer.start()
        self._refresh_ui()
        if self._answer_inputs:
            self._answer_inputs[0][1].setFocus()
        return self._record

    def set_clock_paused(self, paused: bool) -> None:
        self._timer_paused = paused

    def stop_timer(self) -> None:
        self._clock_timer.stop()

    def _on_clock_tick(self) -> None:
        if self._timer_paused or self._record is None or self._record.is_graded:
            return
        self._elapsed_seconds += 1
        self._update_clock_label()

    def _update_clock_label(self) -> None:
        mins = self._elapsed_seconds // 60
        secs = self._elapsed_seconds % 60
        self.clock_lbl.setText(f"{mins:02d}:{secs:02d}")

    def _update_filled_counter(self) -> None:
        total = len(self._answer_inputs)
        filled = sum(1 for _, edit in self._answer_inputs if edit.text().strip())
        self.filled_lbl.setText(self._i18n.t("exam.filled_counter", filled=filled, total=total))

    def _populate_questions(self) -> None:
        while self.questions_layout.count():
            item = self.questions_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._answer_inputs.clear()

        if self._record is None:
            return

        t = self._i18n.t
        lang = self._i18n.language
        multi_lesson = self._record.mode_kind in (MODE_ALL_WORDS, MODE_HARDEST_WORDS)

        for q in self._record.questions:
            row_frame = QFrame()
            row_frame.setProperty("role", "card_subtle")
            rl = QHBoxLayout(row_frame)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.setSpacing(14)

            num_lbl = QLabel(f"{q.question_order}.")
            num_lbl.setFixedWidth(28)
            num_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")
            num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            word_col = QVBoxLayout()
            word_col.setSpacing(2)
            word_lbl = QLabel(q.prompt_text)
            word_lbl.setStyleSheet("font-size: 15px; font-weight: 600;")
            word_lbl.setWordWrap(True)
            word_lbl.setMinimumWidth(200)
            if q.source_language.is_rtl or detect_rtl_text(q.prompt_text):
                word_lbl.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                word_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            word_col.addWidget(word_lbl)

            if multi_lesson:
                src_info = (
                    f"{q.lesson_name}  •  "
                    f"{q.source_language.display_name(lang)} → {q.target_language.display_name(lang)}"
                )
                meta_lbl = QLabel(src_info)
                meta_lbl.setProperty("role", "muted")
                meta_lbl.setStyleSheet("font-size: 11px;")
                word_col.addWidget(meta_lbl)

            ans_edit = QLineEdit()
            ans_edit.setPlaceholderText(t("exam.answer_placeholder"))
            ans_edit.setMinimumHeight(36)
            if q.target_language.is_rtl:
                ans_edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            ans_edit.textChanged.connect(self._on_answer_edited)

            rl.addWidget(num_lbl)
            rl.addLayout(word_col, 1)
            rl.addWidget(ans_edit, 1)
            self.questions_layout.addWidget(row_frame)
            self._answer_inputs.append((q.question_order, ans_edit))

        # Enter moves 1 -> 10; on question 10 moves focus cleanly to Submit button instead of accidental early submit
        for idx, (_order, edit) in enumerate(self._answer_inputs):
            if idx + 1 < len(self._answer_inputs):
                next_edit = self._answer_inputs[idx + 1][1]
                edit.returnPressed.connect(next_edit.setFocus)
            else:
                edit.returnPressed.connect(self.submit_btn.setFocus)

        self._update_filled_counter()

    def _on_answer_edited(self, _text: str) -> None:
        self.activity_ping.emit()
        self._update_filled_counter()

    def _on_submit(self) -> None:
        if self._record is None or self._record.is_graded:
            return
        self.activity_ping.emit()
        answers = {order: edit.text() for order, edit in self._answer_inputs}
        empty_count = sum(1 for v in answers.values() if not v.strip())

        t = self._i18n.t
        if empty_count > 0:
            proceed = show_confirm_dialog(
                self,
                self._theme,
                title=t("exam.incomplete.title"),
                body=t("exam.incomplete.body", empty_count=empty_count, total=len(answers)),
                confirm_text=t("exam.submit_btn"),
                cancel_text=t("common.cancel"),
                destructive=False,
            )
            if not proceed:
                return

        self._clock_timer.stop()
        self._record = self._container.practice_test_engine.submit_test(
            self._record,
            answers,
            duration_seconds=self._elapsed_seconds,
        )
        if self._record.wrong_count == 0:
            self._container.sound_service.play_correct()
        else:
            self._container.sound_service.play_wrong()

        self.mode_stack.setCurrentIndex(1)
        self._refresh_ui()
        self.progress_updated.emit()

    def _on_generate_next(self) -> None:
        if self._mode_key is not None:
            self.load_mode(self._mode_key)

    def _on_back(self) -> None:
        self.stop_timer()
        self.back_requested.emit()

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self.back_btn.setIcon(make_icon("arrow_left", p.text_secondary, 15))
        self.back_btn.setIconSize(icon_size(15))
        self.res_ok_card.set_value_color(p.success)
        self.res_err_card.set_value_color(p.danger)
        if self._record is not None and self._record.is_graded:
            self._render_results()

    def _render_results(self) -> None:
        if self._record is None:
            return
        t = self._i18n.t
        lang = self._i18n.language
        p = self._theme.palette
        rec = self._record

        perfect = rec.wrong_count == 0
        self.result_banner.setProperty("role", "banner_success" if perfect else "banner_danger")
        self.result_banner.style().unpolish(self.result_banner)
        self.result_banner.style().polish(self.result_banner)

        if perfect:
            self.result_banner_lbl.setText(t("tests.result.summary_perfect"))
            self.result_banner_lbl.setStyleSheet(f"color: {p.success}; font-size: 14px; font-weight: 700;")
        else:
            self.result_banner_lbl.setText(
                t("tests.result.summary_partial", correct=rec.correct_count, percent=f"{rec.score_percent:.0f}")
            )
            self.result_banner_lbl.setStyleSheet(f"color: {p.danger}; font-size: 14px; font-weight: 700;")
        self.result_note_lbl.setText(t("tests.result.training_note"))

        self.res_score_card.set_data(t("exam.result.score"), f"{rec.correct_count}/{len(rec.questions)}")
        self.res_pct_card.set_data(t("exam.result.percent"), f"{rec.score_percent:.0f}%")
        self.res_ok_card.set_data(t("exam.result.correct"), str(rec.correct_count))
        self.res_err_card.set_data(t("exam.result.wrong"), str(rec.wrong_count))
        self.res_time_card.set_data(t("exam.result.time"), format_duration(rec.duration_seconds, lang))

        self.results_table.setHorizontalHeaderLabels(
            [
                t("exam.result.col_no"),
                t("exam.result.col_word"),
                t("exam.result.col_user"),
                t("exam.result.col_expected"),
                t("exam.result.col_status"),
            ]
        )
        self.results_table.setRowCount(len(rec.questions))
        for r, q in enumerate(rec.questions):
            is_ok = bool(q.is_correct)
            no_it = QTableWidgetItem(str(q.question_order))
            no_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            w_it = QTableWidgetItem(q.prompt_text)

            ans_disp = q.user_answer.strip() or t("exam.result.empty_ans")
            u_it = QTableWidgetItem(ans_disp)
            u_it.setForeground(QColor(p.success if is_ok else p.danger))

            exp_disp = q.expected_text
            if q.accepted_alternatives:
                exp_disp += f" ({', '.join(q.accepted_alternatives)})"
            e_it = QTableWidgetItem(exp_disp)

            st_it = QTableWidgetItem(
                t("exam.result.status_ok") if is_ok else t("exam.result.status_err")
            )
            st_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            st_it.setForeground(QColor(p.success if is_ok else p.danger))

            bg = QColor(p.success_soft if is_ok else p.danger_soft)
            for c_idx, cell in enumerate((no_it, w_it, u_it, e_it, st_it)):
                cell.setBackground(bg)
                self.results_table.setItem(r, c_idx, cell)
            self.results_table.setRowHeight(r, 34)

    def _refresh_ui(self, _lang: str = "") -> None:
        t = self._i18n.t
        lang = self._i18n.language

        self.back_btn.setText(t("tests.back_to_tests"))
        self.stage_badge.setText(t("tests.badge_training"))
        self.instructions_lbl.setText(t("exam.instructions"))
        self.submit_btn.setText(t("exam.submit_btn"))
        self.next_btn.setText(t("tests.next_btn"))
        self.res_back_btn.setText(t("tests.back_to_tests"))
        for _ord, edit in self._answer_inputs:
            edit.setPlaceholderText(t("exam.answer_placeholder"))

        if self._record is None:
            return

        rec = self._record
        if rec.mode_kind == MODE_ALL_WORDS:
            self.test_title_lbl.setText(t("tests.all_words.title"))
            self.test_sub_lbl.setText(t("tests.all_words.desc"))
        elif rec.mode_kind == MODE_HARDEST_WORDS:
            self.test_title_lbl.setText(t("tests.hardest_words.title"))
            self.test_sub_lbl.setText(t("tests.hardest_words.desc"))
        else:
            self.test_title_lbl.setText(t("tests.lesson.title", name=rec.lesson_name or ""))
            if rec.questions:
                q0 = rec.questions[0]
                self.test_sub_lbl.setText(
                    f"{q0.source_language.display_name(lang)} → {q0.target_language.display_name(lang)}"
                )
            else:
                self.test_sub_lbl.setText("")

        self.info_banner.setVisible(rec.hardest_supplemented and not rec.is_graded)
        if rec.hardest_supplemented:
            self.info_banner_lbl.setText(
                t("tests.hardest_supplemented_note", mistakes=rec.hardest_mistaken_count)
            )

        self.filled_lbl.setVisible(not rec.is_graded)
        self._update_filled_counter()
        self._update_clock_label()
        if rec.is_graded:
            self._render_results()
