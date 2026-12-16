"""Stage 2 (Exam Mode) UI view implementing the 5 consecutive 10/10 exams workflow."""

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

from novivoca.config.constants import REQUIRED_CONSECUTIVE_EXAMS, STATUS_PASSED
from novivoca.core.container import AppContainer
from novivoca.core.languages import detect_rtl_text
from novivoca.i18n.manager import TranslationManager, format_duration
from novivoca.models.domain import ExamRecord, ExamSubmitResult, LessonSummary
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import show_confirm_dialog
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap
from novivoca.ui.widgets.cards import MetricCard, SectionCard


class ExamView(QWidget):
    """Interactive Stage 2 Exam Mode screen with live draft autosave and 5-exam tracker."""

    back_requested = Signal()
    repeat_learning_requested = Signal(int)  # lesson_id (non-destructive repeat after passing)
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

        self._lesson_id: int | None = None
        self._lesson: LessonSummary | None = None
        self._exam: ExamRecord | None = None
        self._last_result: ExamSubmitResult | None = None
        self._resumed = False
        self._elapsed_seconds = 0
        self._timer_paused = False

        # Mapping exam_question_id -> QLineEdit
        self._answer_inputs: list[tuple[int, QLineEdit]] = []

        # Live exam duration clock (1s tick, paused when window minimized/inactive)
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._on_clock_tick)

        # Debounced draft autosave timer
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(500)
        self._autosave_timer.timeout.connect(self.flush_draft_answers)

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

        # Lesson Title + Direction (unified 4px spacing)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.lesson_title_lbl = QLabel()
        self.lesson_title_lbl.setProperty("role", "page_title")
        self.lesson_dir_lbl = QLabel()
        self.lesson_dir_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.lesson_title_lbl)
        title_col.addWidget(self.lesson_dir_lbl)
        root.addLayout(title_col)

        # 5-Exam Tracker Strip Card (Section 18)
        self.tracker_card = QFrame()
        self.tracker_card.setProperty("role", "card")
        tr_l = QVBoxLayout(self.tracker_card)
        tr_l.setContentsMargins(18, 14, 18, 14)
        tr_l.setSpacing(10)

        tr_top = QHBoxLayout()
        self.exam_num_lbl = QLabel()
        self.exam_num_lbl.setProperty("role", "section_title")
        self.streak_lbl = QLabel()
        self.streak_lbl.setStyleSheet("font-weight: 700;")
        tr_top.addWidget(self.exam_num_lbl)
        tr_top.addStretch(1)
        tr_top.addWidget(self.streak_lbl)
        tr_l.addLayout(tr_top)

        slots_row = QHBoxLayout()
        slots_row.setSpacing(8)
        self._slot_labels: list[QLabel] = []
        for _ in range(REQUIRED_CONSECUTIVE_EXAMS):
            sl = QLabel()
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sl.setMinimumHeight(34)
            slots_row.addWidget(sl, 1)
            self._slot_labels.append(sl)
        tr_l.addLayout(slots_row)
        root.addWidget(self.tracker_card)

        # Stack: 0 = taking exam, 1 = exam results (+ optional passed celebration)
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

        self.resumed_banner = QFrame()
        self.resumed_banner.setProperty("role", "banner_info")
        self.resumed_banner.setVisible(False)
        rb_l = QHBoxLayout(self.resumed_banner)
        rb_l.setContentsMargins(14, 10, 14, 10)
        self.resumed_lbl = QLabel()
        self.resumed_lbl.setWordWrap(True)
        rb_l.addWidget(self.resumed_lbl)
        lay.addWidget(self.resumed_banner)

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
        self.submit_btn.clicked.connect(self._on_submit_exam)
        submit_row.addWidget(self.submit_btn)
        lay.addLayout(submit_row)

        self.mode_stack.addWidget(w)

    def _build_results_panel(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # Passed Lesson Celebration Card (shown when lesson just hit 5/5!)
        self.passed_banner = QFrame()
        self.passed_banner.setProperty("role", "banner_success")
        self.passed_banner.setVisible(False)
        pb_l = QHBoxLayout(self.passed_banner)
        pb_l.setContentsMargins(20, 18, 20, 18)
        pb_l.setSpacing(16)
        self.passed_icon = QLabel()
        p_col = QVBoxLayout()
        p_col.setSpacing(6)
        self.passed_title_lbl = QLabel()
        self.passed_title_lbl.setStyleSheet("font-size: 20px; font-weight: 700;")
        self.passed_desc_lbl = QLabel()
        self.passed_desc_lbl.setWordWrap(True)
        p_col.addWidget(self.passed_title_lbl)
        p_col.addWidget(self.passed_desc_lbl)
        pb_l.addWidget(self.passed_icon, 0, Qt.AlignmentFlag.AlignTop)
        pb_l.addLayout(p_col, 1)
        lay.addWidget(self.passed_banner)

        # Result feedback banner
        self.result_banner = QFrame()
        self.result_banner.setProperty("role", "banner_success")
        rb_l = QHBoxLayout(self.result_banner)
        rb_l.setContentsMargins(16, 12, 16, 12)
        self.result_banner_lbl = QLabel()
        self.result_banner_lbl.setWordWrap(True)
        self.result_banner_lbl.setStyleSheet("font-size: 13.5px; font-weight: 600;")
        rb_l.addWidget(self.result_banner_lbl)
        lay.addWidget(self.result_banner)

        # 5 Summary KPI tiles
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

        # Detailed 10-question results table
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

        # Footer action buttons (Passed lesson shows BOTH Repeat lesson + Generate test side by side!)
        act_row = QHBoxLayout()
        act_row.setSpacing(10)
        self.res_back_btn = QPushButton()
        self.res_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.res_back_btn.clicked.connect(self._on_back)

        self.repeat_lesson_btn = QPushButton()
        self.repeat_lesson_btn.setMinimumHeight(42)
        self.repeat_lesson_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.repeat_lesson_btn.clicked.connect(self._on_repeat_learning)
        self.repeat_lesson_btn.setVisible(False)

        self.next_exam_btn = QPushButton()
        self.next_exam_btn.setProperty("role", "primary")
        self.next_exam_btn.setMinimumHeight(42)
        self.next_exam_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_exam_btn.clicked.connect(self._on_generate_next)

        act_row.addWidget(self.res_back_btn)
        act_row.addStretch(1)
        act_row.addWidget(self.repeat_lesson_btn)
        act_row.addWidget(self.next_exam_btn)
        lay.addLayout(act_row)

        self.mode_stack.addWidget(w)

    def load_lesson(self, lesson_id: int) -> None:
        self.flush_draft_answers()
        self._lesson_id = lesson_id
        self._lesson = self._container.lesson_repo.get_summary(lesson_id)
        self._last_result = None

        existing = self._container.exam_engine.get_in_progress_exam(lesson_id)
        self._resumed = existing is not None
        self._exam = self._container.exam_engine.get_or_create_exam(lesson_id)
        self._elapsed_seconds = self._exam.duration_seconds
        self._timer_paused = False

        self._populate_questions_form()
        self.mode_stack.setCurrentIndex(0)
        self._clock_timer.start()
        self._refresh_ui()
        if self._answer_inputs:
            self._answer_inputs[0][1].setFocus()

    def set_clock_paused(self, paused: bool) -> None:
        self._timer_paused = paused

    def stop_active_exam_timer(self) -> None:
        self.flush_draft_answers()
        self._clock_timer.stop()

    def _on_clock_tick(self) -> None:
        if self._timer_paused or self._exam is None or self._exam.status != "in_progress":
            return
        self._elapsed_seconds += 1
        self._update_clock_label()

    def _update_clock_label(self) -> None:
        mins = self._elapsed_seconds // 60
        secs = self._elapsed_seconds % 60
        self.clock_lbl.setText(f"{mins:02d}:{secs:02d}")

    def _populate_questions_form(self) -> None:
        # Clear existing question rows
        while self.questions_layout.count():
            item = self.questions_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._answer_inputs.clear()

        if self._exam is None or self._lesson is None:
            return

        t = self._i18n.t
        src_rtl_default = self._lesson.source_language.is_rtl
        dst_rtl = self._lesson.target_language.is_rtl

        for idx, q in enumerate(self._exam.questions):
            row_frame = QFrame()
            row_frame.setProperty("role", "card_subtle")
            rl = QHBoxLayout(row_frame)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.setSpacing(14)

            num_lbl = QLabel(f"{q.question_order}.")
            num_lbl.setFixedWidth(28)
            num_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")
            num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            word_lbl = QLabel(q.prompt_text)
            word_lbl.setStyleSheet("font-size: 15px; font-weight: 600;")
            word_lbl.setWordWrap(True)
            word_lbl.setMinimumWidth(200)
            if src_rtl_default or detect_rtl_text(q.prompt_text):
                word_lbl.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                word_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            ans_edit = QLineEdit(q.user_answer)
            ans_edit.setPlaceholderText(t("exam.answer_placeholder"))
            ans_edit.setMinimumHeight(36)
            if dst_rtl:
                ans_edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            ans_edit.textEdited.connect(self._on_draft_edited)

            rl.addWidget(num_lbl)
            rl.addWidget(word_lbl, 1)
            rl.addWidget(ans_edit, 1)
            self.questions_layout.addWidget(row_frame)
            self._answer_inputs.append((q.id, ans_edit))

        # Pressing Enter advances smoothly 1..10; on question 10 focuses Submit button instead of accidental early submit
        for idx, (_qid, edit) in enumerate(self._answer_inputs):
            if idx + 1 < len(self._answer_inputs):
                next_edit = self._answer_inputs[idx + 1][1]
                edit.returnPressed.connect(next_edit.setFocus)
            else:
                edit.returnPressed.connect(self.submit_btn.setFocus)
        self._update_filled_counter()

    def _update_filled_counter(self) -> None:
        total = len(self._answer_inputs)
        filled = sum(1 for _qid, edit in self._answer_inputs if edit.text().strip())
        self.filled_lbl.setText(self._i18n.t("exam.filled_counter", filled=filled, total=total))

    def _on_draft_edited(self, _text: str) -> None:
        self.activity_ping.emit()
        self._update_filled_counter()
        self._autosave_timer.start()

    def _collect_answers(self) -> dict[int, str]:
        return {qid: edit.text() for qid, edit in self._answer_inputs}

    def flush_draft_answers(self) -> None:
        if self._exam is None or self._exam.status != "in_progress":
            return
        if not self._answer_inputs:
            return
        self._container.exam_engine.save_draft_answers(
            self._exam.id,
            self._collect_answers(),
            elapsed_seconds=self._elapsed_seconds,
        )

    def _on_submit_exam(self) -> None:
        if self._exam is None or self._exam.status != "in_progress":
            return
        self.activity_ping.emit()
        answers = self._collect_answers()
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

        self._autosave_timer.stop()
        self._clock_timer.stop()

        res = self._container.exam_engine.submit_exam(
            self._exam.id,
            answers,
            duration_seconds=self._elapsed_seconds,
        )
        self._last_result = res
        self._exam = res.exam
        self._lesson = self._container.lesson_repo.get_summary(res.exam.lesson_id)

        if res.exam.passed:
            self._container.sound_service.play_correct()
        else:
            self._container.sound_service.play_wrong()

        self.mode_stack.setCurrentIndex(1)
        self._refresh_ui()
        self.progress_updated.emit()

    def _on_generate_next(self) -> None:
        if self._lesson_id is not None:
            self.load_lesson(self._lesson_id)

    def _on_repeat_learning(self) -> None:
        if self._lesson_id is not None:
            self.stop_active_exam_timer()
            self.repeat_learning_requested.emit(self._lesson_id)

    def _on_back(self) -> None:
        self.stop_active_exam_timer()
        self.back_requested.emit()

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self.back_btn.setIcon(make_icon("arrow_left", p.text_secondary, 15))
        self.back_btn.setIconSize(icon_size(15))
        self.repeat_lesson_btn.setIcon(make_icon("refresh", p.text_primary, 14))
        self.repeat_lesson_btn.setIconSize(icon_size(14))
        self.next_exam_btn.setIcon(make_icon("tests", "#FFFFFF", 14))
        self.next_exam_btn.setIconSize(icon_size(14))
        self.passed_icon.setPixmap(render_svg_pixmap("award", p.success, 44))
        self.res_ok_card.set_value_color(p.success)
        self.res_err_card.set_value_color(p.danger)
        self._refresh_tracker()
        if self._last_result is not None:
            self._render_results()

    def _refresh_tracker(self) -> None:
        if self._lesson is None:
            return
        t = self._i18n.t
        p = self._theme.palette
        streak = self._lesson.current_exam_streak
        displayed_streak = min(streak, REQUIRED_CONSECUTIVE_EXAMS)

        self.streak_lbl.setText(t("exam.streak_current", streak=displayed_streak))
        for i, lbl in enumerate(self._slot_labels, start=1):
            if i <= displayed_streak:
                lbl.setText(t("exam.slot_passed", n=i))
                lbl.setStyleSheet(
                    f"background-color: {p.success_soft}; color: {p.success}; "
                    f"border: 1px solid {p.success_border}; border-radius: 8px; "
                    f"font-weight: 700; font-size: 12px; padding: 4px 8px;"
                )
            else:
                lbl.setText(t("exam.slot_pending", n=i))
                lbl.setStyleSheet(
                    f"background-color: {p.bg_surface_alt}; color: {p.text_secondary}; "
                    f"border: 1px solid {p.border}; border-radius: 8px; "
                    f"font-weight: 500; font-size: 12px; padding: 4px 8px;"
                )

    def _render_results(self) -> None:
        if self._last_result is None or self._lesson is None:
            return
        t = self._i18n.t
        lang = self._i18n.language
        p = self._theme.palette
        res = self._last_result
        exam = res.exam

        # Celebration banner when hitting 5/5 for the first time
        self.passed_banner.setVisible(res.lesson_just_passed)
        if res.lesson_just_passed:
            self.passed_title_lbl.setText(t("exam.passed.title"))
            self.passed_title_lbl.setStyleSheet(f"color: {p.success}; font-size: 20px; font-weight: 700;")
            self.passed_desc_lbl.setText(
                t("exam.passed.desc", name=self._lesson.name, total=self._lesson.word_count)
            )

        if exam.passed:
            self.result_banner.setProperty("role", "banner_success")
            msg = t("exam.result.streak_up", streak=min(res.current_streak, REQUIRED_CONSECUTIVE_EXAMS))
            self.result_banner_lbl.setStyleSheet(f"color: {p.success}; font-size: 13.5px; font-weight: 600;")
        else:
            self.result_banner.setProperty("role", "banner_danger")
            msg = t("exam.result.streak_reset", correct=exam.correct_count)
            if res.lesson_status == STATUS_PASSED:
                msg += "\n" + t("exam.result.passed_repeat_note")
            self.result_banner_lbl.setStyleSheet(f"color: {p.danger}; font-size: 13.5px; font-weight: 600;")

        self.result_banner_lbl.setText(msg)
        self.result_banner.style().unpolish(self.result_banner)
        self.result_banner.style().polish(self.result_banner)

        self.res_score_card.set_data(
            t("exam.result.score"), f"{exam.correct_count}/{exam.total_questions}"
        )
        self.res_pct_card.set_data(t("exam.result.percent"), f"{exam.score_percent:.0f}%")
        self.res_ok_card.set_data(t("exam.result.correct"), str(exam.correct_count))
        self.res_err_card.set_data(t("exam.result.wrong"), str(exam.wrong_count))
        self.res_time_card.set_data(
            t("exam.result.time"), format_duration(exam.duration_seconds, lang)
        )

        self.results_table.setHorizontalHeaderLabels(
            [
                t("exam.result.col_no"),
                t("exam.result.col_word"),
                t("exam.result.col_user"),
                t("exam.result.col_expected"),
                t("exam.result.col_status"),
            ]
        )
        self.results_table.setRowCount(len(exam.questions))
        for r, q in enumerate(exam.questions):
            no_it = QTableWidgetItem(str(q.question_order))
            no_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            w_it = QTableWidgetItem(q.prompt_text)

            ans_disp = q.user_answer.strip() or t("exam.result.empty_ans")
            u_it = QTableWidgetItem(ans_disp)
            u_it.setForeground(QColor(p.success if q.is_correct else p.danger))

            exp_disp = q.expected_text
            if q.accepted_alternatives:
                exp_disp += f" ({', '.join(q.accepted_alternatives)})"
            e_it = QTableWidgetItem(exp_disp)

            st_it = QTableWidgetItem(
                t("exam.result.status_ok") if q.is_correct else t("exam.result.status_err")
            )
            st_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            st_it.setForeground(QColor(p.success if q.is_correct else p.danger))

            row_bg = QColor(p.success_soft if q.is_correct else p.danger_soft)
            for c, cell in enumerate((no_it, w_it, u_it, e_it, st_it)):
                cell.setBackground(row_bg)
                self.results_table.setItem(r, c, cell)
            self.results_table.setRowHeight(r, 34)

    def _refresh_ui(self, _lang: str = "") -> None:
        t = self._i18n.t
        lang = self._i18n.language

        self.back_btn.setText(t("learn.back_to_lessons"))
        self.instructions_lbl.setText(t("exam.instructions"))
        self.submit_btn.setText(t("exam.submit_btn"))
        self.repeat_lesson_btn.setText(t("exam.passed.repeat_btn"))
        self.res_back_btn.setText(t("exam.passed.back_btn"))

        for _qid, edit in self._answer_inputs:
            edit.setPlaceholderText(t("exam.answer_placeholder"))

        if self._lesson is None or self._exam is None:
            self.next_exam_btn.setText(t("exam.next_btn"))
            return

        is_passed = self._lesson.status == STATUS_PASSED
        self.repeat_lesson_btn.setVisible(is_passed and self._exam.status == "completed")
        self.next_exam_btn.setText(
            t("exam.passed.generate_test_btn") if is_passed else t("exam.next_btn")
        )
        self.filled_lbl.setVisible(self._exam.status == "in_progress")
        self._update_filled_counter()
        self.stage_badge.setText(t("exam.practice_badge" if is_passed else "exam.stage_badge"))
        self.lesson_title_lbl.setText(self._lesson.name)
        direction = (
            f"{self._lesson.source_language.display_name(lang)} → "
            f"{self._lesson.target_language.display_name(lang)}"
        )
        self.lesson_dir_lbl.setText(direction)
        self.exam_num_lbl.setText(t("exam.header_num", num=self._exam.exam_number))

        self.resumed_banner.setVisible(self._resumed and self._exam.status == "in_progress")
        if self._resumed:
            self.resumed_lbl.setText(t("exam.resumed_banner", num=self._exam.exam_number))

        self._update_clock_label()
        self._refresh_tracker()
        if self._last_result is not None:
            self._render_results()
