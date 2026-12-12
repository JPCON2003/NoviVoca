"""Historical exam detail modal showing all 10 questions, user answers, and results."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from novivoca.i18n.manager import TranslationManager, format_duration, format_iso_date
from novivoca.models.domain import ExamRecord
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import StyledDialog
from novivoca.ui.widgets.cards import MetricCard


class ExamDetailDialog(StyledDialog):
    """Displays complete question-by-question breakdown of a historical exam."""

    def __init__(
        self,
        exam: ExamRecord,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(theme_manager, parent)
        t = i18n.t
        lang = i18n.language
        p = theme_manager.palette

        self.setWindowTitle(
            t("stats.exam_detail.title", num=exam.exam_number, lesson=exam.lesson_name)
        )
        self.setMinimumSize(820, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title_lbl = QLabel(
            f"{exam.lesson_name} — {t('exam.header_num', num=exam.exam_number)}", self
        )
        title_lbl.setProperty("role", "page_title")

        meta_lbl = QLabel(
            f"{format_iso_date(exam.completed_at or exam.started_at)}  •  "
            f"{t('exam.streak_current', streak=min(exam.streak_after, 5))}",
            self,
        )
        meta_lbl.setProperty("role", "page_subtitle")
        layout.addWidget(title_lbl)
        layout.addWidget(meta_lbl)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        c1 = MetricCard(t("exam.result.score"), f"{exam.correct_count}/{exam.total_questions}", parent=self)
        c2 = MetricCard(t("exam.result.percent"), f"{exam.score_percent:.0f}%", parent=self)
        c3 = MetricCard(t("exam.result.correct"), str(exam.correct_count), parent=self)
        c3.set_value_color(p.success)
        c4 = MetricCard(t("exam.result.wrong"), str(exam.wrong_count), parent=self)
        c4.set_value_color(p.danger)
        c5 = MetricCard(t("exam.result.time"), format_duration(exam.duration_seconds, lang), parent=self)
        for c in (c1, c2, c3, c4, c5):
            kpi_row.addWidget(c, 1)
        layout.addLayout(kpi_row)

        table = QTableWidget(len(exam.questions), 5, self)
        table.setHorizontalHeaderLabels(
            [
                t("exam.result.col_no"),
                t("exam.result.col_word"),
                t("exam.result.col_user"),
                t("exam.result.col_expected"),
                t("exam.result.col_status"),
            ]
        )
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)

        hdr = table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 44)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(4, 108)

        for r, q in enumerate(exam.questions):
            is_ok = bool(q.is_correct)
            no_it = QTableWidgetItem(str(q.question_order))
            no_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            w_it = QTableWidgetItem(q.prompt_text)
            u_it = QTableWidgetItem(q.user_answer.strip() or t("exam.result.empty_ans"))
            u_it.setForeground(QColor(p.success if is_ok else p.danger))
            e_it = QTableWidgetItem(q.expected_text)
            st_it = QTableWidgetItem(
                t("exam.result.status_ok") if is_ok else t("exam.result.status_err")
            )
            st_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            st_it.setForeground(QColor(p.success if is_ok else p.danger))
            bg = QColor(p.success_soft if is_ok else p.danger_soft)
            for c_idx, cell in enumerate((no_it, w_it, u_it, e_it, st_it)):
                cell.setBackground(bg)
                table.setItem(r, c_idx, cell)
            table.setRowHeight(r, 34)

        layout.addWidget(table, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        close_btn = QPushButton(t("common.close"), self)
        close_btn.setProperty("role", "primary")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)
