"""My Lessons (Moje lekcje) view with search, status/language filters, sorting, and rich lesson cards."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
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
from novivoca.i18n.manager import TranslationManager, format_iso_date, format_word_count
from novivoca.models.domain import LessonSummary
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import (
    show_confirm_dialog,
    show_message_dialog,
)
from novivoca.ui.dialogs.lesson_detail_dialog import LessonDetailDialog
from novivoca.ui.dialogs.lesson_edit_dialog import LessonEditDialog
from novivoca.ui.dialogs.passing_rules_dialog import (
    PassingRulesDialog,
    create_help_icon_button,
    style_help_icon_button,
)
from novivoca.ui.icons import icon_size, make_icon
from novivoca.ui.widgets.cards import EmptyStateWidget, StatusBadge
from novivoca.ui.widgets.progress import FiveExamIndicator


class LessonCard(QFrame):
    """Displays complete status, 5+5 progress indicators, and actions for one lesson."""

    start_learning = Signal(int, bool)  # lesson_id, practice_mode
    start_exam = Signal(int)
    view_vocab = Signal(int)
    edit_lesson = Signal(int)
    export_csv = Signal(int)
    reset_lesson = Signal(int)
    repeat_lesson = Signal(int)
    generate_test = Signal(int)
    delete_lesson = Signal(int)

    def __init__(
        self,
        lesson: LessonSummary,
        i18n: TranslationManager,
        theme: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")
        self._lesson = lesson
        t = i18n.t
        lang = i18n.language
        p = theme.palette

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        # Row 1: Title, header, direction + Status badges
        top = QHBoxLayout()
        top.setSpacing(12)

        info_col = QVBoxLayout()
        info_col.setSpacing(3)
        name_lbl = QLabel(lesson.name, self)
        name_lbl.setStyleSheet("font-size: 16.5px; font-weight: 700;")

        direction = (
            f"{lesson.source_language.display_name(lang)} → "
            f"{lesson.target_language.display_name(lang)}"
        )
        meta_parts: list[str] = []
        if lesson.header:
            meta_parts.append(lesson.header)
        meta_parts.append(direction)
        meta_parts.append(format_word_count(lesson.word_count, lang))
        meta_lbl = QLabel("  •  ".join(meta_parts), self)
        meta_lbl.setProperty("role", "muted")

        dates_parts = [
            t("lessons.card.created", date=format_iso_date(lesson.created_at)),
            t("lessons.card.last_activity", date=format_iso_date(lesson.last_activity_at))
            if lesson.last_activity_at
            else t("lessons.card.no_activity"),
        ]
        dates_lbl = QLabel("  •  ".join(dates_parts), self)
        dates_lbl.setStyleSheet(f"font-size: 11.5px; color: {p.text_muted};")

        info_col.addWidget(name_lbl)
        info_col.addWidget(meta_lbl)
        info_col.addWidget(dates_lbl)
        top.addLayout(info_col, 1)

        badge_col = QHBoxLayout()
        badge_col.setSpacing(6)
        if lesson.is_draft:
            badge_col.addWidget(StatusBadge(t("status.draft_badge"), "draft", self))
        else:
            badge_col.addWidget(StatusBadge(t(f"status.{lesson.status}"), lesson.status, self))
        if lesson.has_in_progress_exam:
            badge_col.addWidget(StatusBadge(t("lessons.card.in_progress_exam"), "exam_in_progress", self))
        top.addLayout(badge_col)
        root.addLayout(top)

        # Row 2: Stage 1 progress bar + Stage 2 5-slot exam indicator
        prog_row = QHBoxLayout()
        prog_row.setSpacing(24)

        s1_col = QVBoxLayout()
        s1_col.setSpacing(5)
        s1_lbl = QLabel(
            f"{t('lessons.card.mastered', mastered=lesson.mastered_count, total=lesson.word_count)} ({lesson.learning_percent:.0f}%)",
            self,
        )
        s1_lbl.setProperty("role", "muted")
        bar = QProgressBar(self)
        bar.setRange(0, 100)
        bar.setValue(int(round(lesson.learning_percent)))
        bar.setTextVisible(False)
        if lesson.learning_completed:
            bar.setProperty("variant", "success")
        s1_col.addWidget(s1_lbl)
        s1_col.addWidget(bar)

        s2_col = QVBoxLayout()
        s2_col.setSpacing(5)
        s2_lbl = QLabel(t("lessons.card.exam_streak", streak=lesson.current_exam_streak), self)
        s2_lbl.setProperty("role", "muted")
        exam_ind = FiveExamIndicator(
            streak=lesson.current_exam_streak,
            passed_lesson=(lesson.status == STATUS_PASSED),
            compact=True,
            parent=self,
        )
        exam_ind.set_palette(p)
        s2_col.addWidget(s2_lbl)
        s2_col.addWidget(exam_ind)

        prog_row.addLayout(s1_col, 2)
        prog_row.addLayout(s2_col, 0)
        root.addLayout(prog_row)

        # Row 3: Action buttons (compact padding so all actions sit cleanly without horizontal overflow)
        act_row = QHBoxLayout()
        act_row.setSpacing(6)

        compact_style = "padding: 6px 11px; font-size: 12.5px;"

        # Primary CTA based on lesson stage
        if lesson.status == STATUS_PASSED:
            primary_btn = QPushButton(t("lessons.action.repeat"), self)
            primary_btn.setProperty("role", "primary")
            primary_btn.setIcon(make_icon("refresh", "#FFFFFF", 14))
            primary_btn.setIconSize(icon_size(14))
            primary_btn.setStyleSheet(compact_style)
            primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            primary_btn.clicked.connect(lambda: self.repeat_lesson.emit(lesson.id))
            act_row.addWidget(primary_btn)

            gen_test_btn = QPushButton(t("lessons.action.generate_test"), self)
            gen_test_btn.setProperty("role", "success")
            gen_test_btn.setIcon(make_icon("tests", "#FFFFFF", 14))
            gen_test_btn.setIconSize(icon_size(14))
            gen_test_btn.setStyleSheet(compact_style)
            gen_test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            gen_test_btn.clicked.connect(lambda: self.generate_test.emit(lesson.id))
            act_row.addWidget(gen_test_btn)
        elif lesson.learning_completed and not lesson.is_draft:
            lbl = t("lessons.action.continue_exam") if lesson.has_in_progress_exam else t("lessons.action.start_exam")
            primary_btn = QPushButton(lbl, self)
            primary_btn.setProperty("role", "primary")
            primary_btn.setIcon(make_icon("play", "#FFFFFF", 14))
            primary_btn.setIconSize(icon_size(14))
            primary_btn.setStyleSheet(compact_style)
            primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            primary_btn.clicked.connect(lambda: self.start_exam.emit(lesson.id))
            act_row.addWidget(primary_btn)
        else:
            lbl = (
                t("lessons.action.continue_learning")
                if lesson.status == STATUS_LEARNING
                else t("lessons.action.start_learning")
            )
            primary_btn = QPushButton(lbl, self)
            primary_btn.setProperty("role", "primary")
            primary_btn.setIcon(make_icon("play", "#FFFFFF", 14))
            primary_btn.setIconSize(icon_size(14))
            primary_btn.setStyleSheet(compact_style)
            primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            primary_btn.clicked.connect(lambda: self.start_learning.emit(lesson.id, False))
            act_row.addWidget(primary_btn)

        # Secondary operations
        vocab_btn = QPushButton(t("lessons.action.view_vocab"), self)
        vocab_btn.setIcon(make_icon("list", p.text_primary, 14))
        vocab_btn.setIconSize(icon_size(14))
        vocab_btn.setStyleSheet(compact_style)
        vocab_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        vocab_btn.clicked.connect(lambda: self.view_vocab.emit(lesson.id))

        edit_btn = QPushButton(t("lessons.action.edit"), self)
        edit_btn.setIcon(make_icon("edit", p.text_primary, 14))
        edit_btn.setIconSize(icon_size(14))
        edit_btn.setStyleSheet(compact_style)
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(lambda: self.edit_lesson.emit(lesson.id))

        export_btn = QPushButton(t("lessons.action.export_csv"), self)
        export_btn.setIcon(make_icon("download", p.text_primary, 14))
        export_btn.setIconSize(icon_size(14))
        export_btn.setStyleSheet(compact_style)
        export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        export_btn.clicked.connect(lambda: self.export_csv.emit(lesson.id))

        act_row.addWidget(vocab_btn)
        act_row.addWidget(edit_btn)
        act_row.addWidget(export_btn)
        act_row.addStretch(1)

        reset_btn = QPushButton(t("lessons.action.reset"), self)
        reset_btn.setProperty("role", "ghost")
        reset_btn.setIcon(make_icon("refresh", p.text_secondary, 14))
        reset_btn.setIconSize(icon_size(14))
        reset_btn.setStyleSheet(compact_style)
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(lambda: self.reset_lesson.emit(lesson.id))

        del_btn = QPushButton(t("lessons.action.delete"), self)
        del_btn.setProperty("role", "danger")
        del_btn.setIcon(make_icon("trash", p.danger, 14))
        del_btn.setIconSize(icon_size(14))
        del_btn.setStyleSheet(compact_style)
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(lambda: self.delete_lesson.emit(lesson.id))

        act_row.addWidget(reset_btn)
        act_row.addWidget(del_btn)
        root.addLayout(act_row)


class LessonsView(QWidget):
    """Tab 2: My Lessons management view."""

    open_new_lesson = Signal()
    start_learning = Signal(int, bool)  # lesson_id, practice_mode
    start_exam = Signal(int)            # lesson_id
    lessons_changed = Signal()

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

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)

        # Header with '?' Passing Rules Help Button right beside "My lessons"
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_line = QHBoxLayout()
        title_line.setSpacing(6)
        self.title_lbl = QLabel()
        self.title_lbl.setProperty("role", "page_title")
        self.help_btn = create_help_icon_button(self)
        self.help_btn.clicked.connect(self._show_passing_rules)
        title_line.addWidget(self.title_lbl)
        title_line.addWidget(self.help_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        title_line.addStretch(1)
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setProperty("role", "page_subtitle")
        title_col.addLayout(title_line)
        title_col.addWidget(self.subtitle_lbl)
        header_row.addLayout(title_col, 1)

        self.new_btn = QPushButton()
        self.new_btn.setProperty("role", "primary")
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self.open_new_lesson.emit)
        header_row.addWidget(self.new_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header_row)

        # Filter & Sort Bar Card
        filter_card = QFrame()
        filter_card.setProperty("role", "card")
        fc_layout = QVBoxLayout(filter_card)
        fc_layout.setContentsMargins(16, 14, 16, 14)
        fc_layout.setSpacing(10)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        self.search_input = QLineEdit()
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)

        self.sort_lbl = QLabel()
        self.sort_lbl.setProperty("role", "muted")
        self.sort_combo = QComboBox()
        self.sort_combo.setMinimumWidth(185)
        self.sort_combo.currentIndexChanged.connect(self.refresh)

        row1.addWidget(self.search_input, 1)
        row1.addWidget(self.sort_lbl)
        row1.addWidget(self.sort_combo)
        fc_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)
        self.status_lbl = QLabel()
        self.status_lbl.setProperty("role", "muted")
        self.status_combo = QComboBox()
        self.status_combo.setMinimumWidth(160)
        self.status_combo.currentIndexChanged.connect(self.refresh)

        self.src_lbl = QLabel()
        self.src_lbl.setProperty("role", "muted")
        self.src_combo = QComboBox()
        self.src_combo.setMinimumWidth(145)
        self.src_combo.currentIndexChanged.connect(self.refresh)

        self.dst_lbl = QLabel()
        self.dst_lbl.setProperty("role", "muted")
        self.dst_combo = QComboBox()
        self.dst_combo.setMinimumWidth(145)
        self.dst_combo.currentIndexChanged.connect(self.refresh)

        row2.addWidget(self.status_lbl)
        row2.addWidget(self.status_combo)
        row2.addSpacing(8)
        row2.addWidget(self.src_lbl)
        row2.addWidget(self.src_combo)
        row2.addSpacing(8)
        row2.addWidget(self.dst_lbl)
        row2.addWidget(self.dst_combo)
        row2.addStretch(1)
        fc_layout.addLayout(row2)
        root.addWidget(filter_card)

        # Scrollable list of lesson cards
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_container = QWidget()
        self.list_container.setObjectName("PageContainer")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 4, 8)
        self.list_layout.setSpacing(12)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        self._i18n.language_changed.connect(self._retranslate)
        self._theme.theme_changed.connect(self._apply_theme)
        self._retranslate()
        self._apply_theme()

    def _apply_theme(self, _palette=None) -> None:
        self.new_btn.setIcon(make_icon("plus", "#FFFFFF", 15))
        self.new_btn.setIconSize(icon_size(15))
        style_help_icon_button(self.help_btn, self._i18n, self._theme)
        self.refresh()

    def _show_passing_rules(self) -> None:
        dlg = PassingRulesDialog(self._i18n, self._theme, self)
        dlg.exec()

    def _populate_static_combos(self) -> None:
        t = self._i18n.t
        cur_status = self.status_combo.currentData()
        cur_sort = self.sort_combo.currentData()

        self.status_combo.blockSignals(True)
        self.status_combo.clear()
        self.status_combo.addItem(t("lessons.filter.all"), "all")
        self.status_combo.addItem(t("lessons.filter.not_started"), STATUS_NOT_STARTED)
        self.status_combo.addItem(t("lessons.filter.learning"), STATUS_LEARNING)
        self.status_combo.addItem(t("lessons.filter.exam"), STATUS_EXAM)
        self.status_combo.addItem(t("lessons.filter.passed"), STATUS_PASSED)
        if cur_status is not None:
            idx = self.status_combo.findData(cur_status)
            if idx >= 0:
                self.status_combo.setCurrentIndex(idx)
        self.status_combo.blockSignals(False)

        self.sort_combo.blockSignals(True)
        self.sort_combo.clear()
        self.sort_combo.addItem(t("lessons.sort.created_desc"), "created_desc")
        self.sort_combo.addItem(t("lessons.sort.opened_desc"), "opened_desc")
        self.sort_combo.addItem(t("lessons.sort.alpha_asc"), "alpha_asc")
        self.sort_combo.addItem(t("lessons.sort.alpha_desc"), "alpha_desc")
        self.sort_combo.addItem(t("lessons.sort.words_desc"), "words_desc")
        self.sort_combo.addItem(t("lessons.sort.progress_desc"), "progress_desc")
        if cur_sort is not None:
            idx = self.sort_combo.findData(cur_sort)
            if idx >= 0:
                self.sort_combo.setCurrentIndex(idx)
        self.sort_combo.blockSignals(False)

    def _populate_language_filters(self) -> None:
        t = self._i18n.t
        lang = self._i18n.language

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

    def _retranslate(self, _lang: str = "") -> None:
        t = self._i18n.t
        self.title_lbl.setText(t("lessons.title"))
        self.subtitle_lbl.setText(t("lessons.subtitle"))
        style_help_icon_button(self.help_btn, self._i18n, self._theme)
        self.new_btn.setText(t("lessons.new_btn"))
        self.search_input.setPlaceholderText(t("lessons.search_placeholder"))
        self.sort_lbl.setText(t("lessons.sort.label"))
        self.status_lbl.setText(t("lessons.filter.status"))
        self.src_lbl.setText(t("lessons.filter.source_lang"))
        self.dst_lbl.setText(t("lessons.filter.target_lang"))
        self._populate_static_combos()
        self.refresh()

    def refresh(self) -> None:
        self._populate_language_filters()

        # Clear current items except trailing stretch
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        all_lessons = self._container.lesson_repo.list_summaries()
        filtered = self._container.lesson_service.filter_and_sort_lessons(
            search_query=self.search_input.text(),
            status_filter=str(self.status_combo.currentData() or "all"),
            source_language_id=self.src_combo.currentData(),
            target_language_id=self.dst_combo.currentData(),
            sort_by=str(self.sort_combo.currentData() or "created_desc"),
        )

        if not filtered:
            t = self._i18n.t
            empty = EmptyStateWidget(icon_name="lessons", parent=self.list_container)
            if all_lessons:
                empty.set_content(
                    t("lessons.empty.title"),
                    t("lessons.empty.filtered_desc"),
                    "",
                    icon_color=self._theme.palette.text_secondary,
                )
            else:
                empty.set_content(
                    t("lessons.empty.title"),
                    t("lessons.empty.desc"),
                    t("lessons.new_btn"),
                    icon_color=self._theme.palette.text_secondary,
                )
                empty.cta_btn.clicked.connect(self.open_new_lesson.emit)
            self.list_layout.insertWidget(0, empty)
            return

        for idx, lesson in enumerate(filtered):
            card = LessonCard(lesson, self._i18n, self._theme, self.list_container)
            card.start_learning.connect(self._handle_start_learning)
            card.start_exam.connect(self.start_exam.emit)
            card.view_vocab.connect(self.open_lesson_detail)
            card.edit_lesson.connect(self.open_lesson_edit)
            card.export_csv.connect(self._handle_export_csv)
            card.reset_lesson.connect(self._handle_reset_lesson)
            card.repeat_lesson.connect(self._handle_repeat_lesson)
            card.generate_test.connect(self.start_exam.emit)
            card.delete_lesson.connect(self._handle_delete_lesson)
            self.list_layout.insertWidget(idx, card)

    def _handle_start_learning(self, lesson_id: int, practice_mode: bool) -> None:
        summary = self._container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        if summary.is_draft and not practice_mode:
            t = self._i18n.t
            show_message_dialog(
                self,
                self._theme,
                t("lessons.draft_locked.title"),
                t("lessons.draft_locked.body", count=summary.word_count),
                ok_text=t("common.ok"),
                kind="warning",
            )
            return
        self.start_learning.emit(lesson_id, practice_mode)

    def open_lesson_detail(self, lesson_id: int) -> None:
        dlg = LessonDetailDialog(self._container, self._i18n, self._theme, lesson_id, self)
        dlg.exec()
        self.refresh()

    def open_lesson_edit(self, lesson_id: int) -> None:
        dlg = LessonEditDialog(self._container, self._i18n, self._theme, lesson_id, self)
        if dlg.exec():
            self.refresh()
            self.lessons_changed.emit()

    def _handle_export_csv(self, lesson_id: int) -> None:
        summary = self._container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        t = self._i18n.t
        safe_name = re.sub(r"[^\w\-]+", "_", summary.name).strip("_") or f"lesson_{lesson_id}"
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            t("lessons.export.dialog_title"),
            f"{safe_name}.csv",
            "CSV (*.csv)",
        )
        if not path_str:
            return
        saved = self._container.lesson_service.export_lesson_to_csv(lesson_id, Path(path_str))
        show_message_dialog(
            self,
            self._theme,
            t("common.success"),
            t("lessons.export.success", path=str(saved)),
            ok_text=t("common.ok"),
            kind="success",
        )

    def _handle_reset_lesson(self, lesson_id: int) -> None:
        summary = self._container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        t = self._i18n.t
        ok = show_confirm_dialog(
            self,
            self._theme,
            title=t("lessons.reset_confirm.title"),
            body=t("lessons.reset_confirm.body", name=summary.name),
            confirm_text=t("lessons.action.reset"),
            cancel_text=t("common.cancel"),
            destructive=True,
        )
        if ok:
            self._container.lesson_service.reset_progress(lesson_id)
            self.refresh()
            self.lessons_changed.emit()

    def _handle_repeat_lesson(self, lesson_id: int) -> None:
        """Start Stage 1 practice directly without revoking Passed status (Generate test is a dedicated sibling button)."""
        summary = self._container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        self._container.learning_engine.start_practice_session(lesson_id)
        self.start_learning.emit(lesson_id, True)

    def _handle_delete_lesson(self, lesson_id: int) -> None:
        summary = self._container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        t = self._i18n.t
        ok = show_confirm_dialog(
            self,
            self._theme,
            title=t("lessons.delete_confirm.title"),
            body=t("lessons.delete_confirm.body", name=summary.name),
            confirm_text=t("common.delete"),
            cancel_text=t("common.cancel"),
            destructive=True,
        )
        if ok:
            self._container.lesson_service.delete_lesson(lesson_id)
            self.refresh()
            self.lessons_changed.emit()
