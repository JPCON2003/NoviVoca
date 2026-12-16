"""Tests (Testy) tab located between Home and My Lessons.

Displays fixed top entries:
1. TEST - All words / TEST - Wszystkie słówka
2. TEST - Hardest words / TEST - Najtrudniejsze słówka
3+. Chronologically newest-created lessons first: TEST - <lesson name>
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from novivoca.config.constants import EXAM_QUESTION_COUNT
from novivoca.core.container import AppContainer
from novivoca.core.practice_test_engine import (
    MODE_ALL_WORDS,
    MODE_HARDEST_WORDS,
    lesson_mode_key,
)
from novivoca.i18n.manager import TranslationManager, format_word_count
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import show_message_dialog
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap
from novivoca.ui.widgets.cards import StatusBadge


class _TestOptionCard(QFrame):
    """Single clickable card inside the Tests tab."""

    launch_requested = Signal(str, int)  # mode_key, available_count

    def __init__(
        self,
        mode_key: str,
        title: str,
        subtitle: str,
        available_count: int,
        i18n: TranslationManager,
        theme: ThemeManager,
        badge_text: str = "",
        badge_type: str = "",
        featured: bool = False,
        icon_name: str = "tests",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("role", "card")
        p = theme.palette
        t = i18n.t

        if featured:
            self.setStyleSheet(
                f"QFrame[role='card'] {{ border: 1px solid {p.accent if not p.is_dark else p.border_strong}; "
                f"background-color: {p.bg_card}; border-radius: 12px; }}"
            )

        row = QHBoxLayout(self)
        row.setContentsMargins(20, 16, 20, 16)
        row.setSpacing(16)

        icon_box = QLabel(self)
        icon_col = (p.accent_light if p.is_dark else p.accent) if featured else p.text_secondary
        icon_box.setPixmap(render_svg_pixmap(icon_name, icon_col, 22))
        icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_box.setFixedSize(40, 40)
        icon_box.setStyleSheet(
            f"background-color: {p.accent_soft if featured else p.bg_surface_alt}; "
            f"border-radius: 10px; border: 1px solid {p.border};"
        )

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_lbl = QLabel(title, self)
        title_lbl.setStyleSheet("font-size: 15.5px; font-weight: 700;")
        title_row.addWidget(title_lbl)
        if badge_text:
            title_row.addWidget(StatusBadge(badge_text, badge_type or "not_started", self))
        title_row.addStretch(1)

        sub_lbl = QLabel(subtitle, self)
        sub_lbl.setProperty("role", "muted")
        sub_lbl.setWordWrap(True)

        text_col.addLayout(title_row)
        text_col.addWidget(sub_lbl)

        enough = available_count >= EXAM_QUESTION_COUNT
        start_btn = QPushButton(t("tests.start_btn"), self)
        start_btn.setProperty("role", "primary" if (featured and enough) else "")
        start_btn.setIcon(
            make_icon("play", "#FFFFFF" if (featured and enough) else p.text_primary, 14)
        )
        start_btn.setIconSize(icon_size(14))
        start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        start_btn.clicked.connect(lambda: self.launch_requested.emit(mode_key, available_count))

        row.addWidget(icon_box, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(text_col, 1)
        if not enough:
            chip = StatusBadge(t("tests.insufficient_chip"), "draft", self)
            row.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(start_btn, 0, Qt.AlignmentFlag.AlignVCenter)


class TestsView(QWidget):
    """Tab 2 (between Home and My lessons): 10-word quick tests hub."""

    start_practice_test = Signal(str)  # mode_key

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
        root.setSpacing(18)

        # Unified 4px title/subtitle spacing matching all tabs
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title_lbl = QLabel()
        self.title_lbl.setProperty("role", "page_title")
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setProperty("role", "page_subtitle")
        self.subtitle_lbl.setWordWrap(True)
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        root.addLayout(title_col)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_container = QWidget()
        self.list_container.setObjectName("PageContainer")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 4, 12)
        self.list_layout.setSpacing(12)
        self.list_layout.addStretch(1)
        scroll.setWidget(self.list_container)
        root.addWidget(scroll, 1)

        self._i18n.language_changed.connect(self.refresh)
        self._theme.theme_changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        t = self._i18n.t
        lang = self._i18n.language

        self.title_lbl.setText(t("tests.title"))
        self.subtitle_lbl.setText(t("tests.subtitle"))

        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        total_words, mistaken_words = self._container.practice_test_engine.get_overview_counts()
        idx = 0

        # 1. Always FIRST at the very top: TEST - Wszystkie słówka / TEST - All words
        all_card = _TestOptionCard(
            mode_key=MODE_ALL_WORDS,
            title=t("tests.all_words.title"),
            subtitle=f"{t('tests.all_words.desc')}  •  {t('tests.pool_available', words=format_word_count(total_words, lang))}",
            available_count=total_words,
            i18n=self._i18n,
            theme=self._theme,
            featured=True,
            icon_name="tests",
            parent=self.list_container,
        )
        all_card.launch_requested.connect(self._on_launch_clicked)
        self.list_layout.insertWidget(idx, all_card)
        idx += 1

        # 2. Always SECOND: TEST - Najtrudniejsze słówka / TEST - Hardest words
        hardest_card = _TestOptionCard(
            mode_key=MODE_HARDEST_WORDS,
            title=t("tests.hardest_words.title"),
            subtitle=(
                f"{t('tests.hardest_words.desc')}  •  "
                f"{t('tests.hardest_mistakes_meta', mistakes=mistaken_words, words=format_word_count(total_words, lang))}"
            ),
            available_count=total_words,
            i18n=self._i18n,
            theme=self._theme,
            featured=True,
            icon_name="alert",
            parent=self.list_container,
        )
        hardest_card.launch_requested.connect(self._on_launch_clicked)
        self.list_layout.insertWidget(idx, hardest_card)
        idx += 1

        # 3+. Chronologically newest-created lessons first: TEST - <lesson.name>
        lessons = self._container.lesson_repo.list_summaries()  # already ordered created_at DESC, id DESC
        for ls in lessons:
            direction = (
                f"{ls.source_language.display_name(lang)} → "
                f"{ls.target_language.display_name(lang)}"
            )
            words_str = format_word_count(ls.word_count, lang)
            sub_parts = [direction, words_str]
            if ls.header:
                sub_parts.insert(0, ls.header)
            badge_text = t("status.draft_badge") if ls.is_draft else t(f"status.{ls.status}")
            badge_type = "draft" if ls.is_draft else ls.status

            card = _TestOptionCard(
                mode_key=lesson_mode_key(ls.id),
                title=t("tests.lesson.title", name=ls.name),
                subtitle="  •  ".join(sub_parts),
                available_count=ls.word_count,
                i18n=self._i18n,
                theme=self._theme,
                badge_text=badge_text,
                badge_type=badge_type,
                featured=False,
                icon_name="lessons",
                parent=self.list_container,
            )
            card.launch_requested.connect(self._on_launch_clicked)
            self.list_layout.insertWidget(idx, card)
            idx += 1

    def _on_launch_clicked(self, mode_key: str, available_count: int) -> None:
        t = self._i18n.t
        if available_count < EXAM_QUESTION_COUNT:
            show_message_dialog(
                self,
                self._theme,
                t("tests.insufficient.title"),
                t("tests.insufficient.body", available=available_count),
                ok_text=t("common.ok"),
                kind="warning",
            )
            return
        self.start_practice_test.emit(mode_key)
