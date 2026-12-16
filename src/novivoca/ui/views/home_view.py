"""Home (Start) dashboard view summarizing user progress and weekly activity."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from novivoca.config.constants import (
    STATUS_EXAM,
    STATUS_LEARNING,
    STATUS_NOT_STARTED,
    STATUS_PASSED,
)
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager, format_duration, format_word_count
from novivoca.models.domain import LessonSummary
from novivoca.theme.manager import ThemeManager
from novivoca.ui.icons import icon_size, make_icon
from novivoca.ui.widgets.cards import EmptyStateWidget, MetricCard, SectionCard, StatusBadge
from novivoca.ui.widgets.charts import DailyStudyBarChart
from novivoca.ui.widgets.progress import FiveExamIndicator


class HomeView(QWidget):
    """Main landing dashboard (Tab 1: Start / Home)."""

    open_new_lesson = Signal()
    open_all_lessons = Signal()
    continue_learning = Signal(int, bool)  # lesson_id, practice_mode
    continue_exam = Signal(int)            # lesson_id
    edit_lesson_requested = Signal(int)    # lesson_id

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
        self._active_lesson: LessonSummary | None = None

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
        root.setContentsMargins(32, 28, 32, 32)
        root.setSpacing(22)

        # Header
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title_lbl = QLabel()
        self.title_lbl.setProperty("role", "page_title")
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        header_row.addLayout(title_col, 1)

        self.all_lessons_btn = QPushButton()
        self.all_lessons_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_lessons_btn.clicked.connect(self.open_all_lessons.emit)
        header_row.addWidget(self.all_lessons_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header_row)

        # 4 Top KPI Metric Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.kpi_lessons = MetricCard()
        self.kpi_passed = MetricCard()
        self.kpi_words = MetricCard()
        self.kpi_mastered = MetricCard()
        for card in (self.kpi_lessons, self.kpi_passed, self.kpi_words, self.kpi_mastered):
            kpi_row.addWidget(card, 1)
        root.addLayout(kpi_row)

        # Continue Active Lesson Card
        self.continue_card = SectionCard()
        self._build_continue_card()
        root.addWidget(self.continue_card)

        # Empty State when no active lesson
        self.empty_state = EmptyStateWidget(icon_name="lessons")
        self.empty_state.cta_btn.clicked.connect(self.open_new_lesson.emit)
        root.addWidget(self.empty_state)

        # Weekly Activity Section (2 left stat cards + right 7-day bar chart)
        self.weekly_card = SectionCard()
        weekly_row = QHBoxLayout()
        weekly_row.setSpacing(18)

        left_stats = QVBoxLayout()
        left_stats.setSpacing(12)
        self.weekly_time_card = MetricCard()
        self.weekly_acc_card = MetricCard()
        left_stats.addWidget(self.weekly_time_card)
        left_stats.addWidget(self.weekly_acc_card)
        left_stats.addStretch(1)

        left_wrap = QWidget()
        left_wrap.setLayout(left_stats)
        left_wrap.setMinimumWidth(240)
        left_wrap.setMaximumWidth(300)

        self.weekly_chart = DailyStudyBarChart()
        self.weekly_chart.setMinimumHeight(220)

        weekly_row.addWidget(left_wrap)
        weekly_row.addWidget(self.weekly_chart, 1)
        self.weekly_card.body_layout.addLayout(weekly_row)
        root.addWidget(self.weekly_card)

        root.addStretch(1)

        self._i18n.language_changed.connect(self.refresh)
        self._theme.theme_changed.connect(self._apply_theme)
        self._apply_theme()
        self.refresh()

    def _build_continue_card(self) -> None:
        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        left_info = QVBoxLayout()
        left_info.setSpacing(4)

        self.cont_name_lbl = QLabel()
        self.cont_name_lbl.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.cont_meta_lbl = QLabel()
        self.cont_meta_lbl.setProperty("role", "muted")

        left_info.addWidget(self.cont_name_lbl)
        left_info.addWidget(self.cont_meta_lbl)
        top_row.addLayout(left_info, 1)

        self.cont_badge = StatusBadge()
        top_row.addWidget(self.cont_badge, 0, Qt.AlignmentFlag.AlignTop)
        self.continue_card.body_layout.addLayout(top_row)

        # Progress grid (Stage 1 + Stage 2)
        prog_row = QHBoxLayout()
        prog_row.setSpacing(24)

        s1_col = QVBoxLayout()
        s1_col.setSpacing(6)
        self.cont_learn_lbl = QLabel()
        self.cont_learn_lbl.setProperty("role", "muted")
        self.cont_learn_bar = QProgressBar()
        self.cont_learn_bar.setRange(0, 100)
        self.cont_learn_bar.setTextVisible(False)
        s1_col.addWidget(self.cont_learn_lbl)
        s1_col.addWidget(self.cont_learn_bar)

        s2_col = QVBoxLayout()
        s2_col.setSpacing(6)
        self.cont_exam_lbl = QLabel()
        self.cont_exam_lbl.setProperty("role", "muted")
        self.cont_exam_indicator = FiveExamIndicator(compact=False)
        self.cont_exam_indicator.setFixedHeight(14)
        s2_col.addWidget(self.cont_exam_lbl)
        s2_col.addWidget(self.cont_exam_indicator)

        prog_row.addLayout(s1_col, 2)
        prog_row.addLayout(s2_col, 1)
        self.continue_card.body_layout.addLayout(prog_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        action_row.addStretch(1)
        self.cont_secondary_btn = QPushButton()
        self.cont_secondary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cont_secondary_btn.clicked.connect(self._on_generate_test_clicked)
        self.cont_secondary_btn.setVisible(False)

        self.cont_action_btn = QPushButton()
        self.cont_action_btn.setProperty("role", "primary")
        self.cont_action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cont_action_btn.clicked.connect(self._on_continue_clicked)
        action_row.addWidget(self.cont_secondary_btn)
        action_row.addWidget(self.cont_action_btn)
        self.continue_card.body_layout.addLayout(action_row)

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self.weekly_chart.set_theme(p)
        self.cont_exam_indicator.set_palette(p)
        self.kpi_passed.set_value_color(p.success)
        self.kpi_mastered.set_value_color(p.accent_light if p.is_dark else p.accent)
        self.all_lessons_btn.setIcon(make_icon("arrow_right", p.text_primary, 15))
        self.all_lessons_btn.setIconSize(icon_size(15))
        self.cont_action_btn.setIcon(make_icon("play", "#FFFFFF", 15))
        self.cont_action_btn.setIconSize(icon_size(15))
        self.cont_secondary_btn.setIcon(make_icon("tests", p.text_primary, 15))
        self.cont_secondary_btn.setIconSize(icon_size(15))
        self.empty_state.set_content(
            self._i18n.t("home.empty.title"),
            self._i18n.t("home.empty.desc"),
            self._i18n.t("home.empty.cta"),
            icon_color=p.text_secondary,
        )

    def refresh(self) -> None:
        t = self._i18n.t
        lang = self._i18n.language
        p = self._theme.palette

        self.title_lbl.setText(t("home.title"))
        self.subtitle_lbl.setText(t("home.subtitle"))
        self.all_lessons_btn.setText(t("home.all_lessons_btn"))
        self.continue_card.set_title(t("home.continue.title"))
        self.weekly_card.set_title(t("home.weekly.title"))

        snap = self._container.stats_service.get_home_snapshot()
        self.kpi_lessons.set_data(t("home.kpi.total_lessons"), str(snap.total_lessons))
        self.kpi_passed.set_data(t("home.kpi.passed_lessons"), str(snap.passed_lessons))
        self.kpi_words.set_data(t("home.kpi.total_words"), str(snap.total_words))
        self.kpi_mastered.set_data(t("home.kpi.mastered_words"), str(snap.mastered_words))

        self._active_lesson = snap.last_active_lesson
        if self._active_lesson is not None:
            ls = self._active_lesson
            self.continue_card.setVisible(True)
            self.empty_state.setVisible(False)
            self.cont_name_lbl.setText(ls.name)

            direction = f"{ls.source_language.display_name(lang)} → {ls.target_language.display_name(lang)}"
            words_str = format_word_count(ls.word_count, lang)
            stage_key = {
                STATUS_NOT_STARTED: "home.continue.stage_not_started",
                STATUS_LEARNING: "home.continue.stage_learning",
                STATUS_EXAM: "home.continue.stage_exam",
                STATUS_PASSED: "home.continue.stage_passed",
            }.get(ls.status, "home.continue.stage_not_started")
            self.cont_meta_lbl.setText(f"{direction}  •  {words_str}  •  {t(stage_key)}")

            if ls.is_draft:
                self.cont_badge.set_status(t("status.draft_badge"), "draft")
            else:
                self.cont_badge.set_status(t(f"status.{ls.status}"), ls.status)

            self.cont_learn_lbl.setText(
                t(
                    "home.continue.learning_progress",
                    mastered=ls.mastered_count,
                    total=ls.word_count,
                    percent=ls.learning_percent,
                )
            )
            self.cont_learn_bar.setValue(int(round(ls.learning_percent)))
            self.cont_learn_bar.setProperty("variant", "success" if ls.learning_completed else "")
            self.cont_learn_bar.style().unpolish(self.cont_learn_bar)
            self.cont_learn_bar.style().polish(self.cont_learn_bar)

            self.cont_exam_lbl.setText(t("home.continue.exam_progress", streak=ls.current_exam_streak))
            self.cont_exam_indicator.set_streak(ls.current_exam_streak, passed_lesson=(ls.status == STATUS_PASSED))

            if ls.is_draft:
                self.cont_action_btn.setText(t("home.continue.btn_edit_draft"))
                self.cont_secondary_btn.setVisible(False)
            elif ls.status == STATUS_PASSED:
                self.cont_action_btn.setText(t("home.continue.btn_repeat"))
                self.cont_secondary_btn.setText(t("home.continue.btn_generate_test"))
                self.cont_secondary_btn.setVisible(True)
            elif ls.learning_completed:
                self.cont_action_btn.setText(t("home.continue.btn_exam"))
                self.cont_secondary_btn.setVisible(False)
            elif ls.status == STATUS_LEARNING:
                self.cont_action_btn.setText(t("home.continue.btn_learn"))
                self.cont_secondary_btn.setVisible(False)
            else:
                self.cont_action_btn.setText(t("home.continue.btn_start_learn"))
                self.cont_secondary_btn.setVisible(False)
        else:
            self.continue_card.setVisible(False)
            self.empty_state.setVisible(True)
            self.empty_state.set_content(
                t("home.empty.title"),
                t("home.empty.desc"),
                t("home.empty.cta"),
                icon_color=p.text_secondary,
            )

        # Weekly stats & bar chart
        self.weekly_time_card.set_data(
            t("home.weekly.study_time"),
            format_duration(snap.weekly_active_seconds, lang),
        )
        if snap.total_answers > 0:
            self.weekly_acc_card.set_data(
                t("home.weekly.accuracy"),
                f"{snap.overall_accuracy_percent:.1f}%",
                t("home.weekly.accuracy_sub", count=snap.total_answers),
            )
        else:
            self.weekly_acc_card.set_data(
                t("home.weekly.accuracy"),
                "0.0%",
                t("home.weekly.no_answers"),
            )

        day_keys = [
            "home.day.mon",
            "home.day.tue",
            "home.day.wed",
            "home.day.thu",
            "home.day.fri",
            "home.day.sat",
            "home.day.sun",
        ]
        chart_items = []
        for idx, pt in enumerate(snap.weekly_daily_study):
            day_lbl = t(day_keys[idx]) if idx < len(day_keys) else pt.date_iso[5:]
            tip = f"{pt.date_iso}: {format_duration(pt.active_seconds, lang)}"
            chart_items.append((day_lbl, pt.active_seconds, tip))
        self.weekly_chart.set_empty_text(t("common.no_data"))
        self.weekly_chart.set_data(chart_items)

    def _on_continue_clicked(self) -> None:
        if self._active_lesson is None:
            return
        ls = self._active_lesson
        if ls.is_draft:
            self.edit_lesson_requested.emit(ls.id)
        elif ls.status == STATUS_PASSED:
            # Start non-destructive learning repeat directly (Generate test has its own dedicated button)
            self.continue_learning.emit(ls.id, True)
        elif ls.learning_completed:
            self.continue_exam.emit(ls.id)
        else:
            self.continue_learning.emit(ls.id, False)

    def _on_generate_test_clicked(self) -> None:
        if self._active_lesson is not None:
            self.continue_exam.emit(self._active_lesson.id)
