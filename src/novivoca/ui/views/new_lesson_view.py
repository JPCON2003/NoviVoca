"""3-Step Lesson Creation Wizard with keyboard-friendly manual table and strict CSV import."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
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

from novivoca.config.constants import (
    CSV_HEADERS,
    MAX_WORDS_PER_LESSON,
    MIN_WORDS_FOR_OFFICIAL_STUDY,
    SETTING_DEFAULT_FOREIGN_LANG,
    SETTING_DEFAULT_NATIVE_LANG,
)
from novivoca.core.container import AppContainer
from novivoca.core.csv_service import (
    CsvIssue,
    find_duplicates,
    parse_csv_file,
    write_csv_template,
)
from novivoca.core.lesson_service import LessonValidationError
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import Language
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import show_message_dialog
from novivoca.ui.dialogs.passing_rules_dialog import (
    PassingRulesDialog,
    create_help_icon_button,
    style_help_icon_button,
)
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap
from novivoca.ui.widgets.cards import SectionCard
from novivoca.ui.widgets.language_selector import LanguageSelector


class VocabularyEditorTable(QTableWidget):
    """Editable 3-column table enforcing exact lowercase headers: no | native language | foreign language.

    Supports keyboard navigation and pressing Enter on the last column to insert a new row.
    """

    rows_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, 3, parent)
        self._source_rtl = False
        self._target_rtl = False

        # Mandatory headers — ALWAYS lowercase English regardless of UI language (Section 12 & 13)
        self.setHorizontalHeaderLabels(list(CSV_HEADERS))
        self.verticalHeader().setVisible(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )

        hdr = self.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 64)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        self.itemChanged.connect(lambda _item: self.rows_changed.emit())

    def set_rtl_directions(self, source_rtl: bool, target_rtl: bool) -> None:
        self._source_rtl = source_rtl
        self._target_rtl = target_rtl
        self._apply_cell_alignments()

    def _apply_cell_alignments(self) -> None:
        self.blockSignals(True)
        for r in range(self.rowCount()):
            n_item = self.item(r, 1)
            f_item = self.item(r, 2)
            if n_item:
                n_item.setTextAlignment(
                    (Qt.AlignmentFlag.AlignRight if self._source_rtl else Qt.AlignmentFlag.AlignLeft)
                    | Qt.AlignmentFlag.AlignVCenter
                )
            if f_item:
                f_item.setTextAlignment(
                    (Qt.AlignmentFlag.AlignRight if self._target_rtl else Qt.AlignmentFlag.AlignLeft)
                    | Qt.AlignmentFlag.AlignVCenter
                )
        self.blockSignals(False)

    def add_word_row(
        self,
        native_text: str = "",
        foreign_text: str = "",
        vocab_id: int | None = None,
        focus_native: bool = False,
    ) -> bool:
        if self.rowCount() >= MAX_WORDS_PER_LESSON:
            return False
        self.blockSignals(True)
        row = self.rowCount()
        self.insertRow(row)

        no_item = QTableWidgetItem(str(row + 1))
        no_item.setFlags(no_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        no_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        if vocab_id is not None:
            no_item.setData(Qt.ItemDataRole.UserRole, vocab_id)

        nat_item = QTableWidgetItem(native_text)
        nat_item.setTextAlignment(
            (Qt.AlignmentFlag.AlignRight if self._source_rtl else Qt.AlignmentFlag.AlignLeft)
            | Qt.AlignmentFlag.AlignVCenter
        )
        for_item = QTableWidgetItem(foreign_text)
        for_item.setTextAlignment(
            (Qt.AlignmentFlag.AlignRight if self._target_rtl else Qt.AlignmentFlag.AlignLeft)
            | Qt.AlignmentFlag.AlignVCenter
        )

        self.setItem(row, 0, no_item)
        self.setItem(row, 1, nat_item)
        self.setItem(row, 2, for_item)
        self.setRowHeight(row, 34)
        self.blockSignals(False)

        self.rows_changed.emit()
        if focus_native:
            self.setCurrentCell(row, 1)
            self.editItem(nat_item)
        return True

    def remove_selected_row(self) -> None:
        row = self.currentRow()
        if row < 0:
            return
        self.blockSignals(True)
        self.removeRow(row)
        self._renumber()
        self.blockSignals(False)
        self.rows_changed.emit()

    def clear_all_rows(self) -> None:
        self.blockSignals(True)
        self.setRowCount(0)
        self.blockSignals(False)
        self.rows_changed.emit()

    def load_pairs(self, pairs: list[tuple[str, str]], vocab_ids: list[int | None] | None = None) -> None:
        self.blockSignals(True)
        self.setRowCount(0)
        for idx, (nat, for_) in enumerate(pairs[:MAX_WORDS_PER_LESSON]):
            row = self.rowCount()
            self.insertRow(row)
            no_item = QTableWidgetItem(str(row + 1))
            no_item.setFlags(no_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            no_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if vocab_ids and idx < len(vocab_ids) and vocab_ids[idx] is not None:
                no_item.setData(Qt.ItemDataRole.UserRole, vocab_ids[idx])
            nat_item = QTableWidgetItem(nat)
            for_item = QTableWidgetItem(for_)
            self.setItem(row, 0, no_item)
            self.setItem(row, 1, nat_item)
            self.setItem(row, 2, for_item)
            self.setRowHeight(row, 34)
        self.blockSignals(False)
        self._apply_cell_alignments()
        self.rows_changed.emit()

    def _renumber(self) -> None:
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item is not None:
                item.setText(str(r + 1))

    def get_entries_with_ids(self) -> list[tuple[int | None, str, str]]:
        out: list[tuple[int | None, str, str]] = []
        for r in range(self.rowCount()):
            no_item = self.item(r, 0)
            n_item = self.item(r, 1)
            f_item = self.item(r, 2)
            vid = no_item.data(Qt.ItemDataRole.UserRole) if no_item else None
            nat = n_item.text().strip() if n_item else ""
            for_ = f_item.text().strip() if f_item else ""
            out.append((vid, nat, for_))
        return out

    def get_non_empty_count(self) -> int:
        count = 0
        for _, nat, for_ in self.get_entries_with_ids():
            if nat or for_:
                count += 1
        return count

    def highlight_rows(self, row_indices: set[int], color_hex: str | None) -> None:
        self.blockSignals(True)
        for r in range(self.rowCount()):
            for c in range(3):
                item = self.item(r, c)
                if item is not None:
                    if color_hex and r in row_indices:
                        item.setBackground(QColor(color_hex))
                    else:
                        item.setData(Qt.ItemDataRole.BackgroundRole, None)
        self.blockSignals(False)

    def paste_from_clipboard(self) -> int:
        """Paste tab- or semicolon-separated word pairs from clipboard, respecting the 100-word cap."""
        cb = QApplication.clipboard()
        raw = cb.text() if cb is not None else ""
        if not raw or not raw.strip():
            return 0

        pairs: list[tuple[str, str]] = []
        for line in raw.splitlines():
            clean = line.strip()
            if not clean:
                continue
            if "\t" in line:
                parts = [p.strip() for p in line.split("\t")]
            elif ";" in line:
                parts = [p.strip() for p in line.split(";")]
            else:
                continue
            if len(parts) >= 2 and (parts[0] or parts[1]):
                # Skip header line if user copied 'no | native language | foreign language'
                if parts[0].lower() == "no" and len(parts) >= 3 and parts[1].lower() == "native language":
                    continue
                if len(parts) >= 3 and parts[0].isdigit():
                    pairs.append((parts[1], parts[2]))
                else:
                    pairs.append((parts[0], parts[1]))

        if not pairs:
            return 0

        # Fill starting from the first completely empty row (or current row if empty)
        start_row = self.currentRow()
        if start_row < 0:
            start_row = 0
        else:
            n_it = self.item(start_row, 1)
            f_it = self.item(start_row, 2)
            if (n_it and n_it.text().strip()) or (f_it and f_it.text().strip()):
                # Find first trailing empty row, or append at end
                start_row = self.rowCount()
                for r in range(self.rowCount()):
                    ni = self.item(r, 1)
                    fi = self.item(r, 2)
                    if not (ni and ni.text().strip()) and not (fi and fi.text().strip()):
                        start_row = r
                        break

        self.blockSignals(True)
        inserted = 0
        for nat, for_ in pairs:
            if start_row >= MAX_WORDS_PER_LESSON:
                break
            if start_row >= self.rowCount():
                self.insertRow(start_row)
                no_item = QTableWidgetItem(str(start_row + 1))
                no_item.setFlags(no_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                no_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(start_row, 0, no_item)
                self.setItem(start_row, 1, QTableWidgetItem(""))
                self.setItem(start_row, 2, QTableWidgetItem(""))
                self.setRowHeight(start_row, 34)
            self.item(start_row, 1).setText(nat)
            self.item(start_row, 2).setText(for_)
            start_row += 1
            inserted += 1
        self._renumber()
        self.blockSignals(False)
        self._apply_cell_alignments()
        self.rows_changed.emit()
        return inserted

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if event.matches(QKeySequence.StandardKey.Paste):
            if self.paste_from_clipboard() > 0:
                return
        key = event.key()
        if key == Qt.Key.Key_Delete and self.state() != QAbstractItemView.State.EditingState:
            if self.currentRow() >= 0 and self.rowCount() > 1:
                self.remove_selected_row()
                return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            row = self.currentRow()
            col = self.currentColumn()
            if col == 1:
                self.setCurrentCell(row, 2)
                item = self.item(row, 2)
                if item:
                    self.editItem(item)
                return
            if col == 2:
                if row == self.rowCount() - 1:
                    self.add_word_row(focus_native=True)
                else:
                    self.setCurrentCell(row + 1, 1)
                    item = self.item(row + 1, 1)
                    if item:
                        self.editItem(item)
                return
        super().keyPressEvent(event)

    def eventFilter(self, obj, event) -> bool:  # type: ignore[override]
        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                col = self.currentColumn()
                row = self.currentRow()
                if col == 1:
                    self.commitData(obj)
                    self.closeEditor(obj, self.EndEditHint.NoHint)
                    self.setCurrentCell(row, 2)
                    item = self.item(row, 2)
                    if item:
                        self.editItem(item)
                    return True
                if col == 2:
                    self.commitData(obj)
                    self.closeEditor(obj, self.EndEditHint.NoHint)
                    if row == self.rowCount() - 1:
                        self.add_word_row(focus_native=True)
                    else:
                        self.setCurrentCell(row + 1, 1)
                        item = self.item(row + 1, 1)
                        if item:
                            self.editItem(item)
                    return True
        return super().eventFilter(obj, event)


class CsvDropZone(QFrame):
    """Drag-and-drop CSV upload area."""

    file_dropped = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("role", "drop_zone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(145)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_lbl = QLabel(self)
        self.title_lbl.setProperty("role", "section_title")
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sub_lbl = QLabel(self)
        self.sub_lbl.setProperty("role", "muted")
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose_btn = QPushButton(self)
        self.choose_btn.setProperty("role", "primary")
        self.choose_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.template_btn = QPushButton(self)
        self.template_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        btn_row.addWidget(self.choose_btn)
        btn_row.addWidget(self.template_btn)

        layout.addWidget(self.icon_lbl)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.sub_lbl)
        layout.addSpacing(4)
        layout.addLayout(btn_row)

    def _set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # type: ignore[override]
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(".csv"):
                event.acceptProposedAction()
                self._set_drag_active(True)
                return
        event.ignore()

    def dragLeaveEvent(self, _event) -> None:  # type: ignore[override]
        self._set_drag_active(False)

    def dropEvent(self, event: QDropEvent) -> None:  # type: ignore[override]
        self._set_drag_active(False)
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.file_dropped.emit(urls[0].toLocalFile())


class NewLessonView(QWidget):
    """Tab 3: 3-Step New Lesson Wizard."""

    lesson_created = Signal(int)  # emits new lesson_id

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

        self._resolved_source: Language | None = None
        self._resolved_target: Language | None = None
        self._validated_words: list[tuple[str, str]] = []
        self._user_edited_header = False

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
        root.setSpacing(18)

        # Page header (unified 4px spacing matching Home/My lessons + '?' Passing Rules icon)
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
        root.addLayout(title_col)

        # Stepper indicator row
        step_row = QHBoxLayout()
        step_row.setSpacing(10)
        self._step_pills: list[QLabel] = []
        for _ in range(3):
            pill = QLabel()
            pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pill.setMinimumHeight(34)
            step_row.addWidget(pill, 1)
            self._step_pills.append(pill)
        root.addLayout(step_row)

        # Stacked wizard pages
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        self._build_step1()
        self._build_step2()
        self._build_step3()

        self._i18n.language_changed.connect(self._retranslate)
        self._theme.theme_changed.connect(self._apply_theme)
        self.reset_wizard()
        self._retranslate()
        self._apply_theme()

    # --- Step 1: Lesson Information ---

    def _build_step1(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(16)

        card = SectionCard()
        form = QVBoxLayout()
        form.setSpacing(14)

        self.s1_name_lbl = QLabel()
        self.s1_name_lbl.setStyleSheet("font-weight: 600;")
        self.s1_name_input = QLineEdit()
        self.s1_name_input.setMaxLength(120)

        self.s1_header_lbl = QLabel()
        self.s1_header_lbl.setStyleSheet("font-weight: 600;")
        self.s1_header_input = QLineEdit()
        self.s1_header_input.setMaxLength(160)
        self.s1_header_input.textEdited.connect(self._on_header_edited)

        lang_row = QHBoxLayout()
        lang_row.setSpacing(18)

        src_col = QVBoxLayout()
        src_col.setSpacing(6)
        self.s1_src_lbl = QLabel()
        self.s1_src_lbl.setStyleSheet("font-weight: 600;")
        self.s1_src_selector = LanguageSelector(self._container.language_repo, self._i18n)
        src_col.addWidget(self.s1_src_lbl)
        src_col.addWidget(self.s1_src_selector)

        dst_col = QVBoxLayout()
        dst_col.setSpacing(6)
        self.s1_dst_lbl = QLabel()
        self.s1_dst_lbl.setStyleSheet("font-weight: 600;")
        self.s1_dst_selector = LanguageSelector(self._container.language_repo, self._i18n)
        dst_col.addWidget(self.s1_dst_lbl)
        dst_col.addWidget(self.s1_dst_selector)

        lang_row.addLayout(src_col, 1)
        lang_row.addLayout(dst_col, 1)

        self.s1_error_banner = QFrame()
        self.s1_error_banner.setProperty("role", "banner_danger")
        self.s1_error_banner.setVisible(False)
        err_l = QHBoxLayout(self.s1_error_banner)
        err_l.setContentsMargins(14, 10, 14, 10)
        self.s1_error_lbl = QLabel()
        self.s1_error_lbl.setWordWrap(True)
        err_l.addWidget(self.s1_error_lbl)

        form.addWidget(self.s1_name_lbl)
        form.addWidget(self.s1_name_input)
        form.addWidget(self.s1_header_lbl)
        form.addWidget(self.s1_header_input)
        form.addLayout(lang_row)
        form.addWidget(self.s1_error_banner)
        card.body_layout.addLayout(form)
        lay.addWidget(card)

        nav = QHBoxLayout()
        nav.addStretch(1)
        self.s1_next_btn = QPushButton()
        self.s1_next_btn.setProperty("role", "primary")
        self.s1_next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s1_next_btn.clicked.connect(self._go_step2)
        nav.addWidget(self.s1_next_btn)
        lay.addLayout(nav)
        lay.addStretch(1)

        self.stack.addWidget(w)

    # --- Step 2: Vocabulary (Manual or CSV ONLY) ---

    def _build_step2(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(14)

        # Method switcher + word counter
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        self.s2_manual_btn = QPushButton()
        self.s2_manual_btn.setProperty("role", "segmented")
        self.s2_manual_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_manual_btn.clicked.connect(lambda: self._set_input_method("manual"))

        self.s2_csv_btn = QPushButton()
        self.s2_csv_btn.setProperty("role", "segmented")
        self.s2_csv_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_csv_btn.clicked.connect(lambda: self._set_input_method("csv"))

        self.s2_counter_lbl = QLabel()
        self.s2_counter_lbl.setStyleSheet("font-weight: 700; font-size: 13.5px;")

        top_bar.addWidget(self.s2_manual_btn)
        top_bar.addWidget(self.s2_csv_btn)
        top_bar.addStretch(1)
        top_bar.addWidget(self.s2_counter_lbl)
        lay.addLayout(top_bar)

        # CSV Drop Zone (shown in CSV mode)
        self.csv_drop_zone = CsvDropZone()
        self.csv_drop_zone.choose_btn.clicked.connect(self._browse_csv)
        self.csv_drop_zone.template_btn.clicked.connect(self._download_template)
        self.csv_drop_zone.file_dropped.connect(self._import_csv_path)
        self.csv_drop_zone.setVisible(False)
        lay.addWidget(self.csv_drop_zone)

        # Status / Error / Info banners
        self.s2_status_banner = QFrame()
        self.s2_status_banner.setVisible(False)
        sb_l = QHBoxLayout(self.s2_status_banner)
        sb_l.setContentsMargins(14, 10, 14, 10)
        self.s2_status_lbl = QLabel()
        self.s2_status_lbl.setWordWrap(True)
        sb_l.addWidget(self.s2_status_lbl)
        lay.addWidget(self.s2_status_banner)

        self.s2_draft_banner = QFrame()
        self.s2_draft_banner.setProperty("role", "banner_warning")
        db_l = QHBoxLayout(self.s2_draft_banner)
        db_l.setContentsMargins(14, 8, 14, 8)
        self.s2_draft_lbl = QLabel()
        self.s2_draft_lbl.setWordWrap(True)
        db_l.addWidget(self.s2_draft_lbl)
        lay.addWidget(self.s2_draft_banner)

        # Table toolbar
        tbl_card = SectionCard()
        self.vocab_table = VocabularyEditorTable()
        self.vocab_table.setMinimumHeight(310)
        self.vocab_table.rows_changed.connect(self._on_table_changed)

        tb = QHBoxLayout()
        tb.setSpacing(8)
        self.s2_add_row_btn = QPushButton()
        self.s2_add_row_btn.setProperty("role", "primary")
        self.s2_add_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_add_row_btn.clicked.connect(lambda: self.vocab_table.add_word_row(focus_native=True))

        self.s2_remove_row_btn = QPushButton()
        self.s2_remove_row_btn.setProperty("role", "danger")
        self.s2_remove_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_remove_row_btn.clicked.connect(self.vocab_table.remove_selected_row)

        self.s2_clear_btn = QPushButton()
        self.s2_clear_btn.setProperty("role", "ghost")
        self.s2_clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_clear_btn.clicked.connect(self._clear_table)

        tb.addWidget(self.s2_add_row_btn)
        tb.addWidget(self.s2_remove_row_btn)
        tb.addWidget(self.s2_clear_btn)
        tb.addStretch(1)
        tbl_card.body_layout.addLayout(tb)
        tbl_card.body_layout.addWidget(self.vocab_table)

        self.s2_hint_lbl = QLabel()
        self.s2_hint_lbl.setProperty("role", "muted")
        self.s2_hint_lbl.setWordWrap(True)
        tbl_card.body_layout.addWidget(self.s2_hint_lbl)
        lay.addWidget(tbl_card, 1)

        # Footer navigation
        nav = QHBoxLayout()
        self.s2_back_btn = QPushButton()
        self.s2_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_back_btn.clicked.connect(lambda: self._show_step(0))

        self.s2_next_btn = QPushButton()
        self.s2_next_btn.setProperty("role", "primary")
        self.s2_next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s2_next_btn.clicked.connect(self._go_step3)

        nav.addWidget(self.s2_back_btn)
        nav.addStretch(1)
        nav.addWidget(self.s2_next_btn)
        lay.addLayout(nav)

        self.stack.addWidget(w)

    # --- Step 3: Summary ---

    def _build_step3(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(14)

        meta_card = SectionCard()
        grid_row = QHBoxLayout()
        grid_row.setSpacing(24)

        self._sum_labels: dict[str, tuple[QLabel, QLabel]] = {}
        for key in ("name", "header", "direction", "word_count"):
            col = QVBoxLayout()
            col.setSpacing(4)
            k_lbl = QLabel()
            k_lbl.setProperty("role", "muted")
            v_lbl = QLabel()
            v_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")
            v_lbl.setWordWrap(True)
            col.addWidget(k_lbl)
            col.addWidget(v_lbl)
            grid_row.addLayout(col, 1)
            self._sum_labels[key] = (k_lbl, v_lbl)
        meta_card.body_layout.addLayout(grid_row)
        lay.addWidget(meta_card)

        # 5+5 system reminder card
        info_banner = QFrame()
        info_banner.setProperty("role", "banner_info")
        ib_l = QVBoxLayout(info_banner)
        ib_l.setContentsMargins(16, 12, 16, 12)
        ib_l.setSpacing(4)
        self.s3_sys_title = QLabel()
        self.s3_sys_title.setStyleSheet("font-weight: 700;")
        self.s3_sys_desc = QLabel()
        self.s3_sys_desc.setWordWrap(True)
        ib_l.addWidget(self.s3_sys_title)
        ib_l.addWidget(self.s3_sys_desc)
        lay.addWidget(info_banner)

        # Read-only vocabulary preview table
        self.summary_table = QTableWidget(0, 3)
        self.summary_table.setHorizontalHeaderLabels(list(CSV_HEADERS))
        self.summary_table.verticalHeader().setVisible(False)
        self.summary_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.summary_table.setAlternatingRowColors(True)
        self.summary_table.setMinimumHeight(250)
        hdr = self.summary_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.summary_table.setColumnWidth(0, 64)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.summary_table, 1)

        nav = QHBoxLayout()
        self.s3_back_btn = QPushButton()
        self.s3_back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s3_back_btn.clicked.connect(lambda: self._show_step(1))

        self.s3_create_btn = QPushButton()
        self.s3_create_btn.setProperty("role", "success")
        self.s3_create_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s3_create_btn.clicked.connect(self._create_lesson)

        nav.addWidget(self.s3_back_btn)
        nav.addStretch(1)
        nav.addWidget(self.s3_create_btn)
        lay.addLayout(nav)

        self.stack.addWidget(w)

    # --- Wizard State & Logic ---

    def reset_wizard(self) -> None:
        self._resolved_source = None
        self._resolved_target = None
        self._validated_words = []
        self._user_edited_header = False

        self.s1_name_input.clear()
        self.s1_header_input.setText(self._i18n.t("common.default_lesson_header"))
        self.s1_error_banner.setVisible(False)

        def_src = self._container.settings_repo.get(SETTING_DEFAULT_NATIVE_LANG, "pl")
        def_dst = self._container.settings_repo.get(SETTING_DEFAULT_FOREIGN_LANG, "en")
        self.s1_src_selector.reload_languages(preserve_code=def_src)
        self.s1_dst_selector.reload_languages(preserve_code=def_dst)

        self.vocab_table.clear_all_rows()
        for _ in range(5):
            self.vocab_table.add_word_row()
        self._set_input_method("manual")
        self._hide_s2_status()
        self._show_step(0)

    def _on_header_edited(self, _text: str) -> None:
        self._user_edited_header = True

    def _show_step(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        self._update_stepper_styles()

    def _set_input_method(self, method: str) -> None:
        is_csv = method == "csv"
        self.csv_drop_zone.setVisible(is_csv)
        self.s2_manual_btn.setProperty("active", "false" if is_csv else "true")
        self.s2_csv_btn.setProperty("active", "true" if is_csv else "false")
        for btn in (self.s2_manual_btn, self.s2_csv_btn):
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _update_stepper_styles(self) -> None:
        p = self._theme.palette
        cur = self.stack.currentIndex()
        for i, pill in enumerate(self._step_pills):
            if i == cur:
                pill.setStyleSheet(
                    f"background-color: {p.accent}; color: #FFFFFF; border-radius: 8px; "
                    f"font-weight: 700; padding: 6px 12px;"
                )
            elif i < cur:
                pill.setStyleSheet(
                    f"background-color: {p.success_soft}; color: {p.success}; border: 1px solid {p.success_border}; "
                    f"border-radius: 8px; font-weight: 600; padding: 6px 12px;"
                )
            else:
                pill.setStyleSheet(
                    f"background-color: {p.bg_card}; color: {p.text_secondary}; border: 1px solid {p.border}; "
                    f"border-radius: 8px; font-weight: 500; padding: 6px 12px;"
                )

    def _set_s2_status(self, role: str, text: str) -> None:
        self.s2_status_banner.setProperty("role", role)
        self.s2_status_banner.style().unpolish(self.s2_status_banner)
        self.s2_status_banner.style().polish(self.s2_status_banner)
        self.s2_status_lbl.setText(text)
        self.s2_status_banner.setVisible(True)

    def _hide_s2_status(self) -> None:
        self.s2_status_banner.setVisible(False)

    def _go_step2(self) -> None:
        t = self._i18n.t
        name = self.s1_name_input.text().strip()
        if not name:
            self.s1_error_lbl.setText(t("wizard.err.name_required"))
            self.s1_error_banner.setVisible(True)
            self.s1_name_input.setFocus()
            return

        src = self.s1_src_selector.resolve_language()
        dst = self.s1_dst_selector.resolve_language()
        if src is None or dst is None:
            self.s1_error_lbl.setText(t("wizard.err.custom_lang_empty"))
            self.s1_error_banner.setVisible(True)
            return

        if src.id == dst.id:
            self.s1_error_lbl.setText(t("wizard.err.same_language"))
            self.s1_error_banner.setVisible(True)
            return

        self.s1_error_banner.setVisible(False)
        self._resolved_source = src
        self._resolved_target = dst
        self.vocab_table.set_rtl_directions(src.is_rtl, dst.is_rtl)
        self._on_table_changed()
        self._show_step(1)

    def _on_table_changed(self) -> None:
        t = self._i18n.t
        p = self._theme.palette
        entries = self.vocab_table.get_entries_with_ids()
        filled = sum(1 for _, n, f in entries if n or f)
        self.s2_counter_lbl.setText(t("wizard.word_counter", count=filled))
        at_limit = self.vocab_table.rowCount() >= MAX_WORDS_PER_LESSON
        self.s2_add_row_btn.setEnabled(not at_limit)

        # Highlight duplicates live so user can edit them directly
        pairs = [(n, f) for _, n, f in entries]
        dups = find_duplicates(pairs)
        dup_rows: set[int] = set()
        for d in dups:
            dup_rows.add(d.row_number - 1)
            dup_rows.add(d.first_row_number - 1)
        self.vocab_table.highlight_rows(dup_rows, p.danger_soft if dup_rows else None)

        self.s2_draft_banner.setVisible(0 < filled < MIN_WORDS_FOR_OFFICIAL_STUDY)

        if at_limit:
            self._set_s2_status("banner_warning", t("wizard.limit_reached"))

    def _clear_table(self) -> None:
        self.vocab_table.clear_all_rows()
        self.vocab_table.add_word_row()
        self._hide_s2_status()

    def _format_csv_issue(self, issue: CsvIssue) -> str:
        t = self._i18n.t
        params = dict(issue.params)
        if issue.row_number is not None:
            params["row"] = issue.row_number
        return t(f"csv.err.{issue.code}", **params)

    def _browse_csv(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            self._i18n.t("wizard.csv.choose_file"),
            "",
            "CSV (*.csv)",
        )
        if path_str:
            self._import_csv_path(path_str)

    def _import_csv_path(self, path_str: str) -> None:
        t = self._i18n.t
        res = parse_csv_file(Path(path_str))
        if res.has_structural_errors:
            msgs = "\n".join(self._format_csv_issue(err) for err in res.errors[:6])
            self._set_s2_status("banner_danger", msgs)
            return

        self.vocab_table.load_pairs(res.rows)
        if res.duplicates:
            self._set_s2_status(
                "banner_warning",
                t("wizard.csv.duplicates_found", count=len(res.duplicates)),
            )
        else:
            self._set_s2_status(
                "banner_success",
                t("wizard.csv.loaded_ok", count=len(res.rows)),
            )

    def _download_template(self) -> None:
        t = self._i18n.t
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            t("wizard.csv.download_template"),
            "novivoca_template.csv",
            "CSV (*.csv)",
        )
        if path_str:
            saved = write_csv_template(Path(path_str))
            show_message_dialog(
                self,
                self._theme,
                t("common.success"),
                t("wizard.csv.template_saved", path=str(saved)),
                ok_text=t("common.ok"),
                kind="success",
            )

    def _go_step3(self) -> None:
        t = self._i18n.t
        entries = self.vocab_table.get_entries_with_ids()
        cleaned: list[tuple[str, str]] = []
        for row_idx, (_, nat, for_) in enumerate(entries, start=1):
            if not nat and not for_:
                continue
            if not nat or not for_:
                self._set_s2_status("banner_danger", t("wizard.err.incomplete_rows", row=row_idx))
                return
            cleaned.append((nat, for_))

        if not cleaned:
            self._set_s2_status("banner_danger", t("wizard.err.no_words"))
            return

        if len(cleaned) > MAX_WORDS_PER_LESSON:
            self._set_s2_status("banner_danger", t("wizard.err.too_many_words", count=len(cleaned)))
            return

        dups = find_duplicates(cleaned)
        if dups:
            d = dups[0]
            self._set_s2_status(
                "banner_danger",
                t("wizard.err.duplicates", row=d.row_number, first=d.first_row_number),
            )
            return

        self._hide_s2_status()
        self._validated_words = cleaned
        self._populate_summary()
        self._show_step(2)

    def _populate_summary(self) -> None:
        t = self._i18n.t
        lang = self._i18n.language
        assert self._resolved_source is not None and self._resolved_target is not None

        self._sum_labels["name"][1].setText(self.s1_name_input.text().strip())
        self._sum_labels["header"][1].setText(self.s1_header_input.text().strip() or "—")
        direction = (
            f"{self._resolved_source.display_name(lang)} → "
            f"{self._resolved_target.display_name(lang)}"
        )
        self._sum_labels["direction"][1].setText(direction)
        cnt_text = f"{len(self._validated_words)} / {MAX_WORDS_PER_LESSON}"
        if len(self._validated_words) < MIN_WORDS_FOR_OFFICIAL_STUDY:
            cnt_text += f"  ({t('status.draft_badge')})"
        self._sum_labels["word_count"][1].setText(cnt_text)

        self.summary_table.setRowCount(len(self._validated_words))
        for r, (nat, for_) in enumerate(self._validated_words):
            no_it = QTableWidgetItem(str(r + 1))
            no_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            n_it = QTableWidgetItem(nat)
            f_it = QTableWidgetItem(for_)
            if self._resolved_source.is_rtl:
                n_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if self._resolved_target.is_rtl:
                f_it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.summary_table.setItem(r, 0, no_it)
            self.summary_table.setItem(r, 1, n_it)
            self.summary_table.setItem(r, 2, f_it)
            self.summary_table.setRowHeight(r, 32)

    def _create_lesson(self) -> None:
        t = self._i18n.t
        assert self._resolved_source is not None and self._resolved_target is not None
        try:
            summary = self._container.lesson_service.create_lesson(
                name=self.s1_name_input.text().strip(),
                header=self.s1_header_input.text().strip(),
                source_language_id=self._resolved_source.id,
                target_language_id=self._resolved_target.id,
                words=self._validated_words,
            )
        except LessonValidationError as exc:
            show_message_dialog(
                self, self._theme, t("common.error"), str(exc), ok_text=t("common.ok"), kind="error"
            )
            return

        self.reset_wizard()
        self.lesson_created.emit(summary.id)

    def _show_passing_rules(self) -> None:
        dlg = PassingRulesDialog(self._i18n, self._theme, self)
        dlg.exec()

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        style_help_icon_button(self.help_btn, self._i18n, self._theme)
        self._update_stepper_styles()
        self.csv_drop_zone.icon_lbl.setPixmap(render_svg_pixmap("upload", p.accent, 30))
        self.s2_add_row_btn.setIcon(make_icon("plus", "#FFFFFF", 14))
        self.s2_add_row_btn.setIconSize(icon_size(14))
        self.s2_remove_row_btn.setIcon(make_icon("trash", p.danger, 14))
        self.s2_remove_row_btn.setIconSize(icon_size(14))
        self.s1_next_btn.setIcon(make_icon("arrow_right", "#FFFFFF", 14))
        self.s1_next_btn.setIconSize(icon_size(14))
        self.s2_next_btn.setIcon(make_icon("arrow_right", "#FFFFFF", 14))
        self.s2_next_btn.setIconSize(icon_size(14))
        self.s3_create_btn.setIcon(make_icon("check", "#FFFFFF", 14))
        self.s3_create_btn.setIconSize(icon_size(14))
        self._on_table_changed()

    def _retranslate(self, _lang: str = "") -> None:
        t = self._i18n.t
        self.title_lbl.setText(t("wizard.title"))
        self.subtitle_lbl.setText(t("wizard.subtitle"))
        style_help_icon_button(self.help_btn, self._i18n, self._theme)

        self._step_pills[0].setText(t("wizard.step1"))
        self._step_pills[1].setText(t("wizard.step2"))
        self._step_pills[2].setText(t("wizard.step3"))

        self.s1_name_lbl.setText(t("wizard.lesson_name"))
        self.s1_name_input.setPlaceholderText(t("wizard.lesson_name_placeholder"))
        self.s1_header_lbl.setText(t("wizard.lesson_header"))
        self.s1_header_input.setPlaceholderText(t("wizard.lesson_header_placeholder"))
        if not self._user_edited_header:
            self.s1_header_input.setText(t("common.default_lesson_header"))

        self.s1_src_lbl.setText(t("wizard.native_lang"))
        self.s1_dst_lbl.setText(t("wizard.foreign_lang"))
        self.s1_src_selector.reload_languages()
        self.s1_dst_selector.reload_languages()
        self.s1_next_btn.setText(t("common.next"))

        self.s2_manual_btn.setText(t("wizard.method.manual"))
        self.s2_csv_btn.setText(t("wizard.method.csv"))
        self.csv_drop_zone.title_lbl.setText(t("wizard.csv.drop_title"))
        self.csv_drop_zone.sub_lbl.setText(t("wizard.csv.drop_sub"))
        self.csv_drop_zone.choose_btn.setText(t("wizard.csv.choose_file"))
        self.csv_drop_zone.template_btn.setText(t("wizard.csv.download_template"))
        self.s2_draft_lbl.setText(t("wizard.draft_notice"))
        self.s2_add_row_btn.setText(t("wizard.add_row"))
        self.s2_remove_row_btn.setText(t("wizard.remove_row"))
        self.s2_clear_btn.setText(t("wizard.clear_rows"))
        self.s2_hint_lbl.setText(t("wizard.manual_hint"))
        self.s2_back_btn.setText(t("common.back"))
        self.s2_next_btn.setText(t("common.next"))

        self._sum_labels["name"][0].setText(t("wizard.summary.name"))
        self._sum_labels["header"][0].setText(t("wizard.summary.header"))
        self._sum_labels["direction"][0].setText(t("wizard.summary.direction"))
        self._sum_labels["word_count"][0].setText(t("wizard.summary.word_count"))
        self.s3_sys_title.setText(t("wizard.summary.system_title"))
        self.s3_sys_desc.setText(t("wizard.summary.system_desc"))
        self.s3_back_btn.setText(t("common.back"))
        self.s3_create_btn.setText(t("wizard.create_btn"))
        self._on_table_changed()
