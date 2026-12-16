"""Stage 1 (Learning Mode) UI view implementing the 5-in-a-row mastery workflow."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from novivoca.core.container import AppContainer
from novivoca.core.languages import detect_rtl_text
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import LearningState, LearningSubmitResult
from novivoca.theme.manager import ThemeManager
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap
from novivoca.ui.widgets.cards import MetricCard
from novivoca.ui.widgets.progress import FiveDotIndicator


class LearningView(QWidget):
    """Interactive Stage 1 Learning Mode screen."""

    back_requested = Signal()
    proceed_to_exam = Signal(int)  # lesson_id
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
        self._practice_mode = False
        self._state: LearningState | None = None
        self._last_feedback: LearningSubmitResult | None = None
        self._last_submit_ts: float = 0.0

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

        # Top Bar: Back + Stage Badge + Lesson Title/Direction
        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self.back_btn = QPushButton()
        self.back_btn.setProperty("role", "ghost")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self.back_requested.emit)

        self.stage_badge = QLabel()
        self.stage_badge.setProperty("role", "badge")
        self.stage_badge.setProperty("badge", "learning_in_progress")

        top_row.addWidget(self.back_btn)
        top_row.addStretch(1)
        top_row.addWidget(self.stage_badge)
        root.addLayout(top_row)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.lesson_title_lbl = QLabel()
        self.lesson_title_lbl.setProperty("role", "page_title")
        self.lesson_dir_lbl = QLabel()
        self.lesson_dir_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.lesson_title_lbl)
        title_col.addWidget(self.lesson_dir_lbl)
        root.addLayout(title_col)

        # 4 Live KPI Counters
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.stat_mastered = MetricCard()
        self.stat_remaining = MetricCard()
        self.stat_correct = MetricCard()
        self.stat_wrong = MetricCard()
        for card in (self.stat_mastered, self.stat_remaining, self.stat_correct, self.stat_wrong):
            kpi_row.addWidget(card, 1)
        root.addLayout(kpi_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        root.addWidget(self.progress_bar)

        # Inner stack: 0 = active study, 1 = stage completion celebration
        self.mode_stack = QStackedWidget()
        root.addWidget(self.mode_stack, 1)

        self._build_study_panel()
        self._build_complete_panel()

        self._i18n.language_changed.connect(self._refresh_ui)
        self._theme.theme_changed.connect(self._apply_theme)
        self._apply_theme()

    def _build_study_panel(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(16)

        # Persistent Feedback Banner (remains clearly readable while displaying next word)
        self.feedback_banner = QFrame()
        self.feedback_banner.setProperty("role", "banner_success")
        self.feedback_banner.setVisible(False)
        fb_l = QHBoxLayout(self.feedback_banner)
        fb_l.setContentsMargins(16, 12, 16, 12)
        fb_l.setSpacing(10)
        self.feedback_icon = QLabel()
        self.feedback_lbl = QLabel()
        self.feedback_lbl.setWordWrap(True)
        self.feedback_lbl.setStyleSheet("font-size: 13.5px; font-weight: 500;")
        fb_l.addWidget(self.feedback_icon, 0, Qt.AlignmentFlag.AlignTop)
        fb_l.addWidget(self.feedback_lbl, 1)
        lay.addWidget(self.feedback_banner)

        # Main Translation Prompt Card
        prompt_card = QFrame()
        prompt_card.setProperty("role", "card")
        pc_l = QVBoxLayout(prompt_card)
        pc_l.setContentsMargins(36, 34, 36, 34)
        pc_l.setSpacing(16)
        pc_l.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.prompt_caption_lbl = QLabel()
        self.prompt_caption_lbl.setProperty("role", "muted")
        self.prompt_caption_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.word_lbl = QLabel()
        self.word_lbl.setProperty("role", "prompt_word")
        self.word_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.word_lbl.setWordWrap(True)
        self.word_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        # 5-dot graphical mastery indicator + numeric label
        dots_row = QHBoxLayout()
        dots_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dots_row.setSpacing(14)
        self.five_dots = FiveDotIndicator(0, dot_size=16, spacing=10)
        self.streak_lbl = QLabel()
        self.streak_lbl.setProperty("role", "muted")
        dots_row.addWidget(self.five_dots)
        dots_row.addWidget(self.streak_lbl)

        # Input + Check Button
        input_row = QHBoxLayout()
        input_row.setSpacing(12)
        self.answer_input = QLineEdit()
        self.answer_input.setProperty("role", "answer_input")
        self.answer_input.setMinimumWidth(340)
        self.answer_input.setMaximumWidth(560)
        self.answer_input.returnPressed.connect(self._on_submit)
        self.answer_input.textEdited.connect(lambda _: self.activity_ping.emit())

        self.check_btn = QPushButton()
        self.check_btn.setProperty("role", "primary")
        self.check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_btn.setMinimumHeight(46)
        self.check_btn.setMinimumWidth(150)
        self.check_btn.clicked.connect(self._on_submit)

        self.dont_know_btn = QPushButton()
        self.dont_know_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dont_know_btn.setMinimumHeight(46)
        self.dont_know_btn.clicked.connect(self._on_dont_know)

        input_row.addStretch(1)
        input_row.addWidget(self.answer_input, 2)
        input_row.addWidget(self.check_btn)
        input_row.addWidget(self.dont_know_btn)
        input_row.addStretch(1)

        self.empty_hint_lbl = QLabel()
        self.empty_hint_lbl.setProperty("role", "muted")
        self.empty_hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint_lbl.setWordWrap(True)
        self.empty_hint_lbl.setVisible(False)

        pc_l.addWidget(self.prompt_caption_lbl)
        pc_l.addWidget(self.word_lbl)
        pc_l.addLayout(dots_row)
        pc_l.addSpacing(12)
        pc_l.addLayout(input_row)
        pc_l.addWidget(self.empty_hint_lbl)
        lay.addWidget(prompt_card)
        lay.addStretch(1)

        self.mode_stack.addWidget(w)

    def _build_complete_panel(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)

        card = QFrame()
        card.setProperty("role", "card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 44, 40, 44)
        cl.setSpacing(14)
        cl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.comp_icon_lbl = QLabel()
        self.comp_icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.comp_title_lbl = QLabel()
        self.comp_title_lbl.setProperty("role", "page_title")
        self.comp_title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.comp_title_lbl.setWordWrap(True)

        self.comp_desc_lbl = QLabel()
        self.comp_desc_lbl.setProperty("role", "page_subtitle")
        self.comp_desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.comp_desc_lbl.setWordWrap(True)
        self.comp_desc_lbl.setMaximumWidth(560)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.comp_exam_btn = QPushButton()
        self.comp_exam_btn.setProperty("role", "success")
        self.comp_exam_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.comp_exam_btn.clicked.connect(self._on_proceed_exam)

        self.comp_back_btn = QPushButton()
        self.comp_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.comp_back_btn.clicked.connect(self.back_requested.emit)

        btn_row.addWidget(self.comp_back_btn)
        btn_row.addWidget(self.comp_exam_btn)

        cl.addWidget(self.comp_icon_lbl)
        cl.addWidget(self.comp_title_lbl)
        cl.addWidget(self.comp_desc_lbl)
        cl.addSpacing(10)
        cl.addLayout(btn_row)

        lay.addWidget(card)
        lay.addStretch(1)
        self.mode_stack.addWidget(w)

    def load_lesson(self, lesson_id: int, practice_mode: bool = False) -> None:
        self._lesson_id = lesson_id
        self._practice_mode = practice_mode
        self._last_feedback = None
        self._last_submit_ts = 0.0
        self.feedback_banner.setVisible(False)
        self.empty_hint_lbl.setVisible(False)
        self._container.lesson_repo.touch_opened(lesson_id)
        self._state = self._container.learning_engine.get_state(lesson_id, practice_mode=practice_mode)
        self._refresh_ui()
        if not self._state.learning_completed:
            self.answer_input.clear()
            self.answer_input.setFocus()

    def _on_submit(self) -> None:
        if self._lesson_id is None or self._state is None or self._state.learning_completed:
            return
        now_ts = time.monotonic()
        # Guard against accidental rapid double-Enter tap (< 350 ms)
        if now_ts - self._last_submit_ts < 0.35 and not self.answer_input.text().strip():
            return
        user_text = self.answer_input.text()
        if not user_text.strip():
            # Prevent accidental empty Enter from resetting a word streak (use explicit "Don't know" button instead)
            self.empty_hint_lbl.setText(self._i18n.t("learn.empty_hint"))
            self.empty_hint_lbl.setVisible(True)
            self.answer_input.setFocus()
            return
        self._submit_value(user_text)

    def _on_dont_know(self) -> None:
        if self._lesson_id is None or self._state is None or self._state.learning_completed:
            return
        self._submit_value("")

    def _submit_value(self, user_text: str) -> None:
        assert self._lesson_id is not None
        self._last_submit_ts = time.monotonic()
        self.empty_hint_lbl.setVisible(False)
        self.activity_ping.emit()

        result = self._container.learning_engine.submit_answer(
            self._lesson_id,
            user_text,
            practice_mode=self._practice_mode,
        )
        self._last_feedback = result
        self._state = result.next_state

        if result.is_correct:
            self._container.sound_service.play_correct()
        else:
            self._container.sound_service.play_wrong()

        # Automatically clear field and keep focus for fast keyboard study (Section 17)
        self.answer_input.clear()
        self._refresh_ui()
        self.progress_updated.emit()

        if not self._state.learning_completed:
            self.answer_input.setFocus()

    def _on_proceed_exam(self) -> None:
        if self._lesson_id is not None:
            self.proceed_to_exam.emit(self._lesson_id)

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self.five_dots.set_palette(p)
        self.stat_correct.set_value_color(p.success)
        self.stat_wrong.set_value_color(p.danger)
        self.back_btn.setIcon(make_icon("arrow_left", p.text_secondary, 15))
        self.back_btn.setIconSize(icon_size(15))
        self.comp_icon_lbl.setPixmap(render_svg_pixmap("award", p.success, 52))
        self._render_feedback()

    def _render_feedback(self) -> None:
        res = self._last_feedback
        if res is None:
            self.feedback_banner.setVisible(False)
            return
        t = self._i18n.t
        p = self._theme.palette

        if res.is_correct:
            self.feedback_banner.setProperty("role", "banner_success")
            self.feedback_icon.setPixmap(render_svg_pixmap("check_circle", p.success, 20))
            if res.just_mastered:
                msg = t("learn.feedback.mastered", prompt=res.word.native_text)
            else:
                msg = t(
                    "learn.feedback.correct",
                    prompt=res.word.native_text,
                    expected=res.expected_answer,
                )
            self.feedback_lbl.setStyleSheet(f"color: {p.success}; font-size: 13.5px; font-weight: 600;")
        else:
            self.feedback_banner.setProperty("role", "banner_danger")
            self.feedback_icon.setPixmap(render_svg_pixmap("alert", p.danger, 20))
            expected_disp = res.expected_answer
            if res.accepted_alternatives:
                expected_disp += f" ({', '.join(res.accepted_alternatives)})"
            if res.user_answer.strip():
                msg = t(
                    "learn.feedback.wrong",
                    user=res.user_answer.strip(),
                    prompt=res.word.native_text,
                    expected=expected_disp,
                )
            else:
                msg = t(
                    "learn.feedback.wrong_empty",
                    prompt=res.word.native_text,
                    expected=expected_disp,
                )
            self.feedback_lbl.setStyleSheet(f"color: {p.danger}; font-size: 13.5px; font-weight: 600;")

        self.feedback_lbl.setText(msg)
        self.feedback_banner.style().unpolish(self.feedback_banner)
        self.feedback_banner.style().polish(self.feedback_banner)
        self.feedback_banner.setVisible(True)

    def _refresh_ui(self, _lang: str = "") -> None:
        t = self._i18n.t
        lang = self._i18n.language

        self.back_btn.setText(t("learn.back_to_lessons"))
        self.prompt_caption_lbl.setText(t("learn.prompt_label"))
        self.answer_input.setPlaceholderText(t("learn.input_placeholder"))
        self.check_btn.setText(t("learn.check_btn"))
        self.dont_know_btn.setText(t("learn.dont_know_btn"))
        if self.empty_hint_lbl.isVisible():
            self.empty_hint_lbl.setText(t("learn.empty_hint"))
        self.comp_exam_btn.setText(t("learn.complete.start_exam_btn"))
        self.comp_back_btn.setText(t("learn.complete.back_btn"))

        if self._state is None:
            return

        st = self._state
        ls = st.lesson

        self.stage_badge.setText(t("learn.practice_badge" if st.is_practice_mode else "learn.stage_badge"))
        self.lesson_title_lbl.setText(ls.name)
        direction = (
            f"{ls.source_language.display_name(lang)} → "
            f"{ls.target_language.display_name(lang)}"
        )
        self.lesson_dir_lbl.setText(direction)

        self.stat_mastered.set_data(
            t("learn.stat.mastered"),
            f"{st.mastered_count}/{st.total_words}",
            f"{st.mastery_percent:.1f}%",
        )
        self.stat_remaining.set_data(t("learn.stat.remaining"), str(st.remaining_count))
        self.stat_correct.set_data(t("learn.stat.correct"), str(st.lesson_correct_answers))
        self.stat_wrong.set_data(t("learn.stat.wrong"), str(st.lesson_wrong_answers))

        self.progress_bar.setValue(int(round(st.mastery_percent)))
        self.progress_bar.setProperty("variant", "success" if st.learning_completed else "")
        self.progress_bar.style().unpolish(self.progress_bar)
        self.progress_bar.style().polish(self.progress_bar)

        self._render_feedback()

        if st.learning_completed or st.current_word is None:
            self.mode_stack.setCurrentIndex(1)
            if st.is_practice_mode:
                self.comp_title_lbl.setText(t("learn.complete.practice_title"))
                self.comp_desc_lbl.setText(
                    t("learn.complete.practice_desc", name=ls.name, total=st.total_words)
                )
            else:
                self.comp_title_lbl.setText(t("learn.complete.title"))
                self.comp_desc_lbl.setText(
                    t("learn.complete.desc", name=ls.name, total=st.total_words)
                )
            self.comp_exam_btn.setVisible(not ls.is_draft)
        else:
            self.mode_stack.setCurrentIndex(0)
            word = st.current_word
            self.word_lbl.setText(word.native_text)

            # Respect RTL for Arabic/Hebrew source & target texts (Section 15)
            src_rtl = ls.source_language.is_rtl or detect_rtl_text(word.native_text)
            self.word_lbl.setLayoutDirection(
                Qt.LayoutDirection.RightToLeft if src_rtl else Qt.LayoutDirection.LeftToRight
            )
            dst_rtl = ls.target_language.is_rtl
            self.answer_input.setLayoutDirection(
                Qt.LayoutDirection.RightToLeft if dst_rtl else Qt.LayoutDirection.LeftToRight
            )

            self.five_dots.set_count(word.consecutive_correct)
            self.streak_lbl.setText(t("learn.streak_label", current=word.consecutive_correct))
