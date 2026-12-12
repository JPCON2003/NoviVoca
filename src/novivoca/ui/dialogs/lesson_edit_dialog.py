"""Lesson edit dialog supporting metadata and vocabulary changes with explicit consequence warnings."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from novivoca.config.constants import MAX_WORDS_PER_LESSON, MIN_WORDS_FOR_OFFICIAL_STUDY
from novivoca.core.container import AppContainer
from novivoca.core.csv_service import find_duplicates
from novivoca.core.lesson_service import EditedWordEntry, LessonValidationError
from novivoca.i18n.manager import TranslationManager
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import (
    StyledDialog,
    show_confirm_dialog,
    show_message_dialog,
)
from novivoca.ui.views.new_lesson_view import VocabularyEditorTable


class LessonEditDialog(StyledDialog):
    """Edit lesson name, header, and vocabulary entries per Section 24 rules."""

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

        summary = container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return

        t = i18n.t
        self.setWindowTitle(t("edit.title", name=summary.name))
        self.setMinimumSize(780, 600)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        # Name & Header inputs
        meta_row = QHBoxLayout()
        meta_row.setSpacing(14)

        name_col = QVBoxLayout()
        name_col.setSpacing(4)
        name_lbl = QLabel(t("wizard.lesson_name"), self)
        name_lbl.setStyleSheet("font-weight: 600;")
        self.name_input = QLineEdit(summary.name, self)
        name_col.addWidget(name_lbl)
        name_col.addWidget(self.name_input)

        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(4)
        hdr_lbl = QLabel(t("wizard.lesson_header"), self)
        hdr_lbl.setStyleSheet("font-weight: 600;")
        self.header_input = QLineEdit(summary.header, self)
        hdr_col.addWidget(hdr_lbl)
        hdr_col.addWidget(self.header_input)

        meta_row.addLayout(name_col, 1)
        meta_row.addLayout(hdr_col, 1)
        layout.addLayout(meta_row)

        # Toolbar
        tb = QHBoxLayout()
        tb.setSpacing(8)
        self.add_btn = QPushButton(t("wizard.add_row"), self)
        self.add_btn.setProperty("role", "primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.del_btn = QPushButton(t("wizard.remove_row"), self)
        self.del_btn.setProperty("role", "danger")
        self.del_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.counter_lbl = QLabel(self)
        self.counter_lbl.setStyleSheet("font-weight: 700;")

        tb.addWidget(self.add_btn)
        tb.addWidget(self.del_btn)
        tb.addStretch(1)
        tb.addWidget(self.counter_lbl)
        layout.addLayout(tb)

        # Error banner
        self.err_banner = QFrame(self)
        self.err_banner.setProperty("role", "banner_danger")
        self.err_banner.setVisible(False)
        eb_l = QHBoxLayout(self.err_banner)
        eb_l.setContentsMargins(12, 8, 12, 8)
        self.err_lbl = QLabel(self)
        self.err_lbl.setWordWrap(True)
        eb_l.addWidget(self.err_lbl)
        layout.addWidget(self.err_banner)

        # Editable vocabulary table
        self.table = VocabularyEditorTable(self)
        self.table.set_rtl_directions(
            summary.source_language.is_rtl,
            summary.target_language.is_rtl,
        )
        vocab = container.lesson_repo.get_vocabulary(lesson_id)
        self.table.load_pairs(
            [(v.native_text, v.foreign_text) for v in vocab],
            [v.id for v in vocab],
        )
        self.table.rows_changed.connect(self._on_table_changed)
        layout.addWidget(self.table, 1)

        self.add_btn.clicked.connect(lambda: self.table.add_word_row(focus_native=True))
        self.del_btn.clicked.connect(self.table.remove_selected_row)

        # Draft warning if < 20
        self.draft_lbl = QLabel(t("wizard.draft_notice"), self)
        self.draft_lbl.setProperty("role", "muted")
        self.draft_lbl.setWordWrap(True)
        layout.addWidget(self.draft_lbl)

        # Footer buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton(t("common.cancel"), self)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton(t("common.save"), self)
        save_btn.setProperty("role", "primary")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        self._on_table_changed()

    def _on_table_changed(self) -> None:
        t = self._i18n.t
        p = self._theme_manager.palette
        entries = self.table.get_entries_with_ids()
        filled = sum(1 for _, n, f in entries if n or f)
        self.counter_lbl.setText(t("wizard.word_counter", count=filled))
        self.add_btn.setEnabled(self.table.rowCount() < MAX_WORDS_PER_LESSON)
        self.draft_lbl.setVisible(0 < filled < MIN_WORDS_FOR_OFFICIAL_STUDY)

        dups = find_duplicates([(n, f) for _, n, f in entries])
        dup_rows: set[int] = set()
        for d in dups:
            dup_rows.add(d.row_number - 1)
            dup_rows.add(d.first_row_number - 1)
        self.table.highlight_rows(dup_rows, p.danger_soft if dup_rows else None)

    def _save(self) -> None:
        t = self._i18n.t
        name = self.name_input.text().strip()
        if not name:
            self.err_lbl.setText(t("wizard.err.name_required"))
            self.err_banner.setVisible(True)
            return

        raw = self.table.get_entries_with_ids()
        edited: list[EditedWordEntry] = []
        pairs: list[tuple[str, str]] = []
        for idx, (vid, nat, for_) in enumerate(raw, start=1):
            if not nat and not for_:
                continue
            if not nat or not for_:
                self.err_lbl.setText(t("wizard.err.incomplete_rows", row=idx))
                self.err_banner.setVisible(True)
                return
            edited.append(EditedWordEntry(vid, nat, for_))
            pairs.append((nat, for_))

        if not edited:
            self.err_lbl.setText(t("wizard.err.no_words"))
            self.err_banner.setVisible(True)
            return

        if len(edited) > MAX_WORDS_PER_LESSON:
            self.err_lbl.setText(t("wizard.err.too_many_words", count=len(edited)))
            self.err_banner.setVisible(True)
            return

        dups = find_duplicates(pairs)
        if dups:
            d = dups[0]
            self.err_lbl.setText(t("wizard.err.duplicates", row=d.row_number, first=d.first_row_number))
            self.err_banner.setVisible(True)
            return

        self.err_banner.setVisible(False)

        # Analyze impact per Section 24 and inform user before applying vocabulary changes
        impact = self._container.lesson_service.analyze_edit_impact(self._lesson_id, edited)
        if not impact.metadata_only:
            detail_lines: list[str] = []
            if impact.modified_word_ids:
                detail_lines.append(t("edit.impact.modified", count=len(impact.modified_word_ids)))
            if impact.added_count:
                detail_lines.append(t("edit.impact.added", count=impact.added_count))
            if impact.deleted_count:
                detail_lines.append(t("edit.impact.deleted", count=impact.deleted_count))

            confirmed = show_confirm_dialog(
                self,
                self._theme_manager,
                title=t("edit.impact_confirm.title"),
                body=t("edit.impact_confirm.body", details="\n".join(detail_lines)),
                confirm_text=t("common.save"),
                cancel_text=t("common.cancel"),
                destructive=False,
            )
            if not confirmed:
                return

        try:
            self._container.lesson_service.update_lesson(
                lesson_id=self._lesson_id,
                name=name,
                header=self.header_input.text().strip(),
                edited_words=edited,
            )
        except LessonValidationError as exc:
            show_message_dialog(
                self,
                self._theme_manager,
                t("common.error"),
                str(exc),
                ok_text=t("common.ok"),
                kind="error",
            )
            return

        self.accept()
