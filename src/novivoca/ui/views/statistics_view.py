"""Statistics (Statystyki) analytics dashboard with 15 KPIs, 4 vector charts, hardest words, and exam history."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novivoca.config.constants import STAGE_EXAM, STAGE_LEARNING
from novivoca.core.container import AppContainer
from novivoca.core.stats_service import StatsFilter
from novivoca.i18n.manager import TranslationManager, format_duration, format_iso_date
from novivoca.models.domain import ExamRecord
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.exam_detail_dialog import ExamDetailDialog
from novivoca.ui.widgets.cards import MetricCard, SectionCard
from novivoca.ui.widgets.charts import (
    AccuracyDonutChart,
    DailyStudyBarChart,
    ExamScoresLineChart,
    MasteryProgressChart,
)


class StatisticsView(QWidget):
    """Tab 4: Full Analytics Dashboard."""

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
        self._exam_records: list[ExamRecord] = []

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
        root.setSpacing(20)

        # Page Header (unified 4px spacing)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title_lbl = QLabel()
        self.title_lbl.setProperty("role", "page_title")
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        root.addLayout(title_col)

        # Filter Bar Card
        filter_card = QFrame()
        filter_card.setProperty("role", "card")
        fc_l = QVBoxLayout(filter_card)
        fc_l.setContentsMargins(16, 14, 16, 14)
        fc_l.setSpacing(10)

        f_row1 = QHBoxLayout()
        f_row1.setSpacing(10)
        self.period_lbl = QLabel()
        self.period_lbl.setProperty("role", "muted")
        self.period_combo = QComboBox()
        self.period_combo.setMinimumWidth(145)
        self.period_combo.currentIndexChanged.connect(self._on_period_changed)

        self.from_lbl = QLabel()
        self.from_lbl.setProperty("role", "muted")
        self.from_date = QDateEdit()
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("yyyy-MM-dd")
        self.from_date.setDate(QDate.currentDate().addDays(-30))
        self.from_date.dateChanged.connect(self.refresh)

        self.to_lbl = QLabel()
        self.to_lbl.setProperty("role", "muted")
        self.to_date = QDateEdit()
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("yyyy-MM-dd")
        self.to_date.setDate(QDate.currentDate())
        self.to_date.dateChanged.connect(self.refresh)

        self.stage_lbl = QLabel()
        self.stage_lbl.setProperty("role", "muted")
        self.stage_combo = QComboBox()
        self.stage_combo.setMinimumWidth(145)
        self.stage_combo.currentIndexChanged.connect(self.refresh)

        f_row1.addWidget(self.period_lbl)
        f_row1.addWidget(self.period_combo)
        f_row1.addWidget(self.from_lbl)
        f_row1.addWidget(self.from_date)
        f_row1.addWidget(self.to_lbl)
        f_row1.addWidget(self.to_date)
        f_row1.addSpacing(8)
        f_row1.addWidget(self.stage_lbl)
        f_row1.addWidget(self.stage_combo)
        f_row1.addStretch(1)
        fc_l.addLayout(f_row1)

        f_row2 = QHBoxLayout()
        f_row2.setSpacing(10)
        self.lesson_lbl = QLabel()
        self.lesson_lbl.setProperty("role", "muted")
        self.lesson_combo = QComboBox()
        self.lesson_combo.setMinimumWidth(190)
        self.lesson_combo.currentIndexChanged.connect(self.refresh)

        self.src_lbl = QLabel()
        self.src_lbl.setProperty("role", "muted")
        self.src_combo = QComboBox()
        self.src_combo.setMinimumWidth(140)
        self.src_combo.currentIndexChanged.connect(self.refresh)

        self.dst_lbl = QLabel()
        self.dst_lbl.setProperty("role", "muted")
        self.dst_combo = QComboBox()
        self.dst_combo.setMinimumWidth(140)
        self.dst_combo.currentIndexChanged.connect(self.refresh)

        f_row2.addWidget(self.lesson_lbl)
        f_row2.addWidget(self.lesson_combo)
        f_row2.addSpacing(8)
        f_row2.addWidget(self.src_lbl)
        f_row2.addWidget(self.src_combo)
        f_row2.addSpacing(8)
        f_row2.addWidget(self.dst_lbl)
        f_row2.addWidget(self.dst_combo)
        f_row2.addStretch(1)
        fc_l.addLayout(f_row2)
        root.addWidget(filter_card)

        # 15 KPI Cards Grid (3 rows x 5 columns)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self._kpi_keys = [
            "study_time",
            "total_lessons",
            "passed_lessons",
            "total_words",
            "mastered_words",
            "total_answers",
            "correct_answers",
            "wrong_answers",
            "accuracy",
            "completed_exams",
            "perfect_exams",
            "avg_exam_score",
            "current_streak",
            "longest_streak",
            "active_days",
        ]
        self._kpis: dict[str, MetricCard] = {}
        for idx, key in enumerate(self._kpi_keys):
            card = MetricCard()
            self._kpis[key] = card
            kpi_grid.addWidget(card, idx // 5, idx % 5)
        root.addLayout(kpi_grid)

        # 4 Charts in 2x2 Grid
        charts_grid = QGridLayout()
        charts_grid.setSpacing(16)

        self.daily_card = SectionCard()
        self.daily_chart = DailyStudyBarChart()
        self.daily_card.body_layout.addWidget(self.daily_chart)

        self.donut_card = SectionCard()
        self.donut_chart = AccuracyDonutChart()
        self.donut_card.body_layout.addWidget(self.donut_chart)

        self.exam_line_card = SectionCard()
        self.exam_line_chart = ExamScoresLineChart()
        self.exam_line_card.body_layout.addWidget(self.exam_line_chart)

        self.mastery_card = SectionCard()
        self.mastery_chart = MasteryProgressChart()
        self.mastery_card.body_layout.addWidget(self.mastery_chart)

        charts_grid.addWidget(self.daily_card, 0, 0)
        charts_grid.addWidget(self.donut_card, 0, 1)
        charts_grid.addWidget(self.exam_line_card, 1, 0)
        charts_grid.addWidget(self.mastery_card, 1, 1)
        root.addLayout(charts_grid)

        # Hardest Words Ranking Table
        self.hardest_card = SectionCard()
        self.hardest_empty_lbl = QLabel()
        self.hardest_empty_lbl.setProperty("role", "muted")
        self.hardest_table = QTableWidget(0, 7)
        self.hardest_table.verticalHeader().setVisible(False)
        self.hardest_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.hardest_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.hardest_table.setAlternatingRowColors(True)
        self.hardest_table.setMinimumHeight(210)
        hh = self.hardest_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for col in (3, 4, 5, 6):
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.hardest_table.setColumnWidth(col, 86)
        self.hardest_card.body_layout.addWidget(self.hardest_empty_lbl)
        self.hardest_card.body_layout.addWidget(self.hardest_table)
        root.addWidget(self.hardest_card)

        # Exam History Table
        self.history_card = SectionCard()
        self.exam_detail_btn = QPushButton()
        self.exam_detail_btn.setProperty("role", "primary")
        self.exam_detail_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.exam_detail_btn.clicked.connect(self._open_selected_exam_detail)
        self.history_card.add_header_widget(self.exam_detail_btn)

        self.history_hint_lbl = QLabel()
        self.history_hint_lbl.setProperty("role", "muted")
        self.history_empty_lbl = QLabel()
        self.history_empty_lbl.setProperty("role", "muted")

        self.history_table = QTableWidget(0, 7)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setMinimumHeight(220)
        self.history_table.doubleClicked.connect(self._open_selected_exam_detail)
        eh = self.history_table.horizontalHeader()
        eh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.history_table.setColumnWidth(0, 52)
        eh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        eh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.history_table.setColumnWidth(2, 145)
        for col in (3, 4, 5, 6):
            eh.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.history_table.setColumnWidth(col, 88)

        self.history_card.body_layout.addWidget(self.history_hint_lbl)
        self.history_card.body_layout.addWidget(self.history_empty_lbl)
        self.history_card.body_layout.addWidget(self.history_table)
        root.addWidget(self.history_card)

        self._i18n.language_changed.connect(self._retranslate)
        self._theme.theme_changed.connect(self._apply_theme)
        self._retranslate()
        self._apply_theme()

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self.daily_chart.set_theme(p)
        self.donut_chart.set_theme(p)
        self.exam_line_chart.set_theme(p)
        self.mastery_chart.set_theme(p)
        self._kpis["correct_answers"].set_value_color(p.success)
        self._kpis["wrong_answers"].set_value_color(p.danger)
        self._kpis["passed_lessons"].set_value_color(p.success)
        self._kpis["perfect_exams"].set_value_color(p.success)
        self.refresh()

    def _sync_custom_dates_visibility(self) -> None:
        is_custom = self.period_combo.currentData() == "custom"
        self.from_lbl.setVisible(is_custom)
        self.from_date.setVisible(is_custom)
        self.to_lbl.setVisible(is_custom)
        self.to_date.setVisible(is_custom)

    def _on_period_changed(self, _idx: int) -> None:
        self._sync_custom_dates_visibility()
        self.refresh()

    def _populate_static_filters(self) -> None:
        t = self._i18n.t
        cur_p = self.period_combo.currentData() or "all_time"
        cur_s = self.stage_combo.currentData()

        self.period_combo.blockSignals(True)
        self.period_combo.clear()
        self.period_combo.addItem(t("stats.filter.all_time"), "all_time")
        self.period_combo.addItem(t("stats.filter.today"), "today")
        self.period_combo.addItem(t("stats.filter.last_7"), "last_7")
        self.period_combo.addItem(t("stats.filter.last_30"), "last_30")
        self.period_combo.addItem(t("stats.filter.last_90"), "last_90")
        self.period_combo.addItem(t("stats.filter.custom"), "custom")
        idx = self.period_combo.findData(cur_p)
        if idx >= 0:
            self.period_combo.setCurrentIndex(idx)
        self.period_combo.blockSignals(False)

        self.stage_combo.blockSignals(True)
        self.stage_combo.clear()
        self.stage_combo.addItem(t("stats.filter.stage_all"), None)
        self.stage_combo.addItem(t("stats.filter.stage_learning"), STAGE_LEARNING)
        self.stage_combo.addItem(t("stats.filter.stage_exam"), STAGE_EXAM)
        if cur_s is not None:
            idx = self.stage_combo.findData(cur_s)
            if idx >= 0:
                self.stage_combo.setCurrentIndex(idx)
        self.stage_combo.blockSignals(False)

        self._sync_custom_dates_visibility()

    def _populate_dynamic_filters(self) -> None:
        t = self._i18n.t
        lang = self._i18n.language

        cur_lesson = self.lesson_combo.currentData()
        self.lesson_combo.blockSignals(True)
        self.lesson_combo.clear()
        self.lesson_combo.addItem(t("stats.filter.all_lessons"), None)
        for ls in self._container.lesson_repo.list_summaries():
            self.lesson_combo.addItem(ls.name, ls.id)
        if cur_lesson is not None:
            idx = self.lesson_combo.findData(cur_lesson)
            if idx >= 0:
                self.lesson_combo.setCurrentIndex(idx)
        self.lesson_combo.blockSignals(False)

        for combo, langs in (
            (self.src_combo, self._container.language_repo.list_used_source_languages()),
            (self.dst_combo, self._container.language_repo.list_used_target_languages()),
        ):
            cur = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(t("lessons.filter.any_lang"), None)
            langs.sort(key=lambda l: l.display_name(lang).casefold())
            for lg in langs:
                combo.addItem(lg.display_name(lang), lg.id)
            if cur is not None:
                idx = combo.findData(cur)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            combo.blockSignals(False)

    def _build_filter(self) -> StatsFilter:
        today = date.today()
        period = self.period_combo.currentData() or "all_time"
        date_from: str | None = None
        date_to: str | None = None

        if period == "today":
            date_from = today.isoformat()
            date_to = today.isoformat()
        elif period == "last_7":
            date_from = (today - timedelta(days=6)).isoformat()
            date_to = today.isoformat()
        elif period == "last_30":
            date_from = (today - timedelta(days=29)).isoformat()
            date_to = today.isoformat()
        elif period == "last_90":
            date_from = (today - timedelta(days=89)).isoformat()
            date_to = today.isoformat()
        elif period == "custom":
            date_from = self.from_date.date().toString("yyyy-MM-dd")
            date_to = self.to_date.date().toString("yyyy-MM-dd")
            if date_from > date_to:
                date_from, date_to = date_to, date_from

        return StatsFilter(
            date_from=date_from,
            date_to=date_to,
            lesson_id=self.lesson_combo.currentData(),
            source_language_id=self.src_combo.currentData(),
            target_language_id=self.dst_combo.currentData(),
            stage=self.stage_combo.currentData(),
        )

    def _retranslate(self, _lang: str = "") -> None:
        t = self._i18n.t
        self.title_lbl.setText(t("stats.title"))
        self.subtitle_lbl.setText(t("stats.subtitle"))
        self.period_lbl.setText(t("stats.filter.period"))
        self.from_lbl.setText(t("stats.filter.from"))
        self.to_lbl.setText(t("stats.filter.to"))
        self.stage_lbl.setText(t("stats.filter.stage"))
        self.lesson_lbl.setText(t("stats.filter.lesson"))
        self.src_lbl.setText(t("stats.filter.src_lang"))
        self.dst_lbl.setText(t("stats.filter.dst_lang"))

        self.daily_card.set_title(t("stats.chart.daily_time"))
        self.donut_card.set_title(t("stats.chart.accuracy_split"))
        self.exam_line_card.set_title(t("stats.chart.exam_scores"))
        self.mastery_card.set_title(t("stats.chart.mastery_progress"))
        self.hardest_card.set_title(t("stats.hardest.title"))
        self.history_card.set_title(t("stats.exams.title"))
        self.exam_detail_btn.setText(t("stats.exams.open_detail"))
        self.history_hint_lbl.setText(t("stats.exams.hint"))
        self.hardest_empty_lbl.setText(t("stats.hardest.empty"))
        self.history_empty_lbl.setText(t("stats.exams.empty"))

        self.hardest_table.setHorizontalHeaderLabels(
            [
                t("stats.hardest.col_word"),
                t("stats.hardest.col_translation"),
                t("stats.hardest.col_lesson"),
                t("stats.hardest.col_correct"),
                t("stats.hardest.col_wrong"),
                t("stats.hardest.col_accuracy"),
                t("stats.hardest.col_attempts"),
            ]
        )
        self.history_table.setHorizontalHeaderLabels(
            [
                t("stats.exams.col_num"),
                t("stats.exams.col_lesson"),
                t("stats.exams.col_date"),
                t("stats.exams.col_score"),
                t("stats.exams.col_percent"),
                t("stats.exams.col_duration"),
                t("stats.exams.col_streak"),
            ]
        )

        empty_msg = t("stats.chart.empty")
        for chart in (self.daily_chart, self.donut_chart, self.exam_line_chart, self.mastery_chart):
            chart.set_empty_text(empty_msg)

        self._populate_static_filters()
        self.refresh()

    def refresh(self) -> None:
        self._populate_dynamic_filters()
        t = self._i18n.t
        lang = self._i18n.language
        p = self._theme.palette

        snap = self._container.stats_service.get_statistics(self._build_filter())

        # Populate all 15 KPIs cleanly (zero-division safe)
        kpi_values = {
            "study_time": format_duration(snap.total_active_seconds, lang),
            "total_lessons": str(snap.total_lessons),
            "passed_lessons": str(snap.passed_lessons),
            "total_words": str(snap.total_words),
            "mastered_words": str(snap.mastered_words),
            "total_answers": str(snap.total_answers),
            "correct_answers": str(snap.correct_answers),
            "wrong_answers": str(snap.wrong_answers),
            "accuracy": f"{snap.accuracy_percent:.1f}%",
            "completed_exams": str(snap.completed_exams),
            "perfect_exams": str(snap.perfect_exams),
            "avg_exam_score": f"{snap.average_exam_score:.1f}%",
            "current_streak": f"{snap.selected_lesson_exam_streak}/5"
            if snap.selected_lesson_exam_streak is not None
            else "—",
            "longest_streak": f"{snap.longest_exam_streak}",
            "active_days": str(snap.active_days),
        }
        for key in self._kpi_keys:
            self._kpis[key].set_data(t(f"stats.kpi.{key}"), kpi_values[key])

        # Chart 1: Daily study time bar chart
        daily_items = [
            (pt.date_iso[5:], pt.active_seconds, f"{pt.date_iso}: {format_duration(pt.active_seconds, lang)}")
            for pt in snap.daily_study
        ]
        self.daily_chart.set_data(daily_items)

        # Chart 2: Correct vs Wrong donut
        self.donut_chart.set_data(
            snap.correct_answers,
            snap.wrong_answers,
            t("stats.kpi.correct_answers"),
            t("stats.kpi.wrong_answers"),
        )

        # Chart 3: Exam scores line chart
        exam_pts = [
            (
                f"#{e.exam_number}",
                e.score_percent,
                f"{e.lesson_name} #{e.exam_number}: {e.correct_count}/{e.total_questions} ({e.score_percent:.0f}%)",
            )
            for e in snap.exam_history
        ]
        self.exam_line_chart.set_data(exam_pts)

        # Chart 4: Vocabulary mastery timeline
        mast_pts = [
            (
                m.date_iso[5:],
                float(m.cumulative_mastered),
                f"{m.date_iso}: {m.cumulative_mastered}",
            )
            for m in snap.mastery_timeline
        ]
        self.mastery_chart.set_data(mast_pts)

        # Hardest words ranking table
        has_hardest = len(snap.hardest_words) > 0
        self.hardest_empty_lbl.setVisible(not has_hardest)
        self.hardest_table.setVisible(has_hardest)
        self.hardest_table.setRowCount(len(snap.hardest_words))
        for r, hw in enumerate(snap.hardest_words):
            cells = [
                QTableWidgetItem(hw.native_text),
                QTableWidgetItem(hw.foreign_text),
                QTableWidgetItem(hw.lesson_name),
                QTableWidgetItem(str(hw.correct_count)),
                QTableWidgetItem(str(hw.wrong_count)),
                QTableWidgetItem(f"{hw.accuracy_percent:.1f}%"),
                QTableWidgetItem(str(hw.total_attempts)),
            ]
            cells[3].setForeground(QColor(p.success))
            cells[4].setForeground(QColor(p.danger))
            for col in (3, 4, 5, 6):
                cells[col].setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            for c_idx, cell in enumerate(cells):
                self.hardest_table.setItem(r, c_idx, cell)
            self.hardest_table.setRowHeight(r, 34)

        # Exam history table (newest first)
        self._exam_records = list(reversed(snap.exam_history))
        has_exams = len(self._exam_records) > 0
        self.history_empty_lbl.setVisible(not has_exams)
        self.history_hint_lbl.setVisible(has_exams)
        self.history_table.setVisible(has_exams)
        self.exam_detail_btn.setEnabled(has_exams)
        self.history_table.setRowCount(len(self._exam_records))
        for r, ex in enumerate(self._exam_records):
            cells = [
                QTableWidgetItem(f"#{ex.exam_number}"),
                QTableWidgetItem(ex.lesson_name),
                QTableWidgetItem(format_iso_date(ex.completed_at or ex.started_at)),
                QTableWidgetItem(f"{ex.correct_count}/{ex.total_questions}"),
                QTableWidgetItem(f"{ex.score_percent:.0f}%"),
                QTableWidgetItem(format_duration(ex.duration_seconds, lang)),
                QTableWidgetItem(f"{min(ex.streak_after, 5)}/5"),
            ]
            score_col = QColor(p.success if ex.passed else p.danger)
            cells[3].setForeground(score_col)
            cells[4].setForeground(score_col)
            for col in (0, 2, 3, 4, 5, 6):
                cells[col].setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            for c_idx, cell in enumerate(cells):
                self.history_table.setItem(r, c_idx, cell)
            self.history_table.setRowHeight(r, 34)

    def _open_selected_exam_detail(self) -> None:
        row = self.history_table.currentRow()
        if row < 0 and self._exam_records:
            row = 0
        if row < 0 or row >= len(self._exam_records):
            return
        exam_id = self._exam_records[row].id
        full_exam = self._container.exam_engine.get_exam(exam_id)
        if full_exam is None:
            return
        dlg = ExamDetailDialog(full_exam, self._i18n, self._theme, self)
        dlg.exec()
