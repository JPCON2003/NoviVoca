"""Dialogs for viewing lesson vocabulary and managing optional accepted answers."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager, format_word_count
from novivoca.models.domain import VocabularyItem
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import StyledDialog, show_message_dialog


class AcceptedAnswersDialog(StyledDialog):
    """Manage optional additional accepted translations for a single word (Section 19)."""

    def __init__(
        self,
        container: AppContainer,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        vocab_item: VocabularyItem,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(theme_manager, parent)
        self._container = container
        self._i18n = i18n
        self._vocab = vocab_item

        t = i18n.t
        self.setWindowTitle(t("detail.alts_title"))
        self.setMinimumSize(460, 360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        prompt_lbl = QLabel(
            t("detail.alts_prompt", native=vocab_item.native_text, foreign=vocab_item.foreign_text),
            self,
        )
        prompt_lbl.setProperty("role", "section_title")
        prompt_lbl.setWordWrap(True)

        desc_lbl = QLabel(t("detail.alts_desc"), self)
        desc_lbl.setProperty("role", "muted")
        desc_lbl.setWordWrap(True)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input_edit = QLineEdit(self)
        self.input_edit.setPlaceholderText(t("detail.alts_placeholder"))
        self.input_edit.returnPressed.connect(self._add_answer)

        add_btn = QPushButton(t("detail.alts_add"), self)
        add_btn.setProperty("role", "primary")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._add_answer)
        input_row.addWidget(self.input_edit, 1)
        input_row.addWidget(add_btn)

        self.list_widget = QListWidget(self)

        btn_row = QHBoxLayout()
        remove_btn = QPushButton(t("detail.alts_remove"), self)
        remove_btn.setProperty("role", "danger")
        remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        remove_btn.clicked.connect(self._remove_selected)

        close_btn = QPushButton(t("common.close"), self)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)

        btn_row.addWidget(remove_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)

        layout.addWidget(prompt_lbl)
        layout.addWidget(desc_lbl)
        layout.addLayout(input_row)
        layout.addWidget(self.list_widget, 1)
        layout.addLayout(btn_row)

        self._reload()

    def _reload(self) -> None:
        self.list_widget.clear()
        alts = self._container.lesson_service.list_accepted_answers(self._vocab.id)
        for aa in alts:
            item = QListWidgetItem(aa.answer_text)
            item.setData(Qt.ItemDataRole.UserRole, aa.id)
            self.list_widget.addItem(item)

    def _add_answer(self) -> None:
        text = self.input_edit.text().strip()
        if not text:
            return
        try:
            self._container.lesson_service.add_accepted_answer(self._vocab.id, text)
            self.input_edit.clear()
            self._reload()
        except sqlite3.IntegrityError:
            show_message_dialog(
                self,
                self._theme_manager,
                self._i18n.t("common.warning"),
                self._i18n.t("detail.alts_duplicate"),
                ok_text=self._i18n.t("common.ok"),
                kind="warning",
            )

    def _remove_selected(self) -> None:
        item = self.list_widget.currentItem()
        if item is None:
            return
        aa_id = int(item.data(Qt.ItemDataRole.UserRole))
        self._container.lesson_service.delete_accepted_answer(aa_id)
        self._reload()


class LessonDetailDialog(StyledDialog):
    """Displays complete vocabulary table, mastery status, and accepted alternatives for a lesson."""

    def __init__(
        self,
        container: AppContainer,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        lesson_id: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(theme_manager, parent)
        self._container = container
        self._i18n = i18n
        self._lesson_id = lesson_id
        self._vocab_items: list[VocabularyItem] = []

        summary = container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return

        t = i18n.t
        lang = i18n.language
        self.setWindowTitle(t("detail.title", name=summary.name))
        self.setMinimumSize(820, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title_lbl = QLabel(summary.name, self)
        title_lbl.setProperty("role", "page_title")
        direction = (
            f"{summary.source_language.display_name(lang)} → "
            f"{summary.target_language.display_name(lang)}"
        )
        sub_parts = [direction, format_word_count(summary.word_count, lang)]
        if summary.header:
            sub_parts.insert(0, summary.header)
        sub_lbl = QLabel("  •  ".join(sub_parts), self)
        sub_lbl.setProperty("role", "page_subtitle")

        layout.addWidget(title_lbl)
        layout.addWidget(sub_lbl)

        self.table = QTableWidget(0, 6, self)
        self.table.setHorizontalHeaderLabels(
            [
                t("detail.col_no"),
                t("detail.col_native"),
                t("detail.col_foreign"),
                t("detail.col_alts"),
                t("detail.col_progress"),
                t("detail.col_stats"),
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._manage_alternatives)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 48)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 86)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 110)

        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        alts_btn = QPushButton(t("detail.manage_alts_btn"), self)
        alts_btn.setProperty("role", "primary")
        alts_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        alts_btn.clicked.connect(self._manage_alternatives)

        close_btn = QPushButton(t("common.close"), self)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)

        btn_row.addWidget(alts_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._reload_table()

    def _reload_table(self) -> None:
        self._vocab_items = self._container.lesson_repo.get_vocabulary(self._lesson_id)
        summary = self._container.lesson_repo.get_summary(self._lesson_id)
        src_rtl = summary.source_language.is_rtl if summary else False
        dst_rtl = summary.target_language.is_rtl if summary else False

        self.table.setRowCount(len(self._vocab_items))
        for r, item in enumerate(self._vocab_items):
            no_it = QTableWidgetItem(str(r + 1))
            no_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            n_it = QTableWidgetItem(item.native_text)
            if src_rtl:
                n_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            f_it = QTableWidgetItem(item.foreign_text)
            if dst_rtl:
                f_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            alts_str = ", ".join(a.answer_text for a in item.accepted_answers) or "—"
            a_it = QTableWidgetItem(alts_str)

            prog_str = "5/5 ✓" if item.is_mastered else f"{item.consecutive_correct}/5"
            p_it = QTableWidgetItem(prog_str)
            p_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            attempts = item.total_correct + item.total_wrong
            if attempts > 0:
                acc = round((item.total_correct / attempts) * 100.0, 1)
                s_str = f"{acc:.0f}% ({item.total_correct}/{attempts})"
            else:
                s_str = "—"
            s_it = QTableWidgetItem(s_str)
            s_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            for c, cell in enumerate((no_it, n_it, f_it, a_it, p_it, s_it)):
                self.table.setItem(r, c, cell)
            self.table.setRowHeight(r, 34)

    def _manage_alternatives(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._vocab_items):
            return
        dlg = AcceptedAnswersDialog(
            self._container,
            self._i18n,
            self._theme_manager,
            self._vocab_items[row],
            self,
        )
        dlg.exec()
        self._reload_table()
