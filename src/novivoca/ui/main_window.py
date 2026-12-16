"""Main NoviVoca desktop window with left navigation sidebar, stacked views, and active study tracker."""

from __future__ import annotations

import os
import time
from typing import Optional

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from novivoca import APP_NAME, APP_SLOGAN, APP_VERSION_TAG
from novivoca.config.constants import (
    IDLE_TIMEOUT_SECONDS,
    SETTING_AUTO_CHECK_UPDATES,
    SETTING_SKIPPED_UPDATE_VERSION,
    STAGE_EXAM,
    STAGE_LEARNING,
    STATUS_PASSED,
)
from novivoca.config.paths import get_branding_dir
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import UpdateCheckResult, UpdateInfo
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.update_dialog import UpdateCheckWorker, UpdateDialog
from novivoca.ui.icons import icon_size, make_icon
from novivoca.ui.views.exam_view import ExamView
from novivoca.ui.views.home_view import HomeView
from novivoca.ui.views.learning_view import LearningView
from novivoca.ui.views.lessons_view import LessonsView
from novivoca.ui.views.new_lesson_view import NewLessonView
from novivoca.ui.views.practice_test_view import PracticeTestView
from novivoca.ui.views.settings_view import SettingsView
from novivoca.ui.views.statistics_view import StatisticsView
from novivoca.ui.views.tests_view import TestsView


class MainWindow(QMainWindow):
    """Primary Windows 11 desktop shell for NoviVoca v1.1.0."""

    TAB_HOME = "home"
    TAB_TESTS = "tests"
    TAB_LESSONS = "lessons"
    TAB_NEW_LESSON = "new_lesson"
    TAB_STATISTICS = "statistics"
    TAB_SETTINGS = "settings"

    def __init__(
        self,
        container: AppContainer,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
    ) -> None:
        super().__init__()
        self.container = container
        self.i18n = i18n
        self.theme_manager = theme_manager

        self.setWindowTitle(f"{APP_NAME} — {APP_SLOGAN}")
        self.resize(1240, 820)
        self.setMinimumSize(1000, 680)

        icon_path = get_branding_dir() / "icon_nv.ico"
        if not icon_path.exists():
            icon_path = get_branding_dir() / "icon_nv_256.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        # Active study session state (STRICTLY only while in Learning or Exam views)
        self._active_session_id: Optional[int] = None
        self._active_stage: Optional[str] = None
        self._pending_active_seconds = 0
        self._last_activity_ts = time.monotonic()
        self._window_focused = True

        self._study_tick_timer = QTimer(self)
        self._study_tick_timer.setInterval(1000)
        self._study_tick_timer.timeout.connect(self._on_study_timer_tick)
        self._study_tick_timer.start()

        # Root horizontal layout: Left Sidebar + Right Content Stack
        central = QWidget(self)
        central.setObjectName("CentralRoot")
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left Navigation Sidebar
        self.sidebar = QFrame(central)
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(232)
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(14, 20, 14, 16)
        sb_layout.setSpacing(6)

        # Brand Header
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(6, 0, 6, 14)
        brand_row.setSpacing(10)

        self.brand_icon_lbl = QLabel(self.sidebar)
        nv_png = get_branding_dir() / "icon_nv_64.png"
        if nv_png.exists():
            pm = QPixmap(str(nv_png)).scaled(
                36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self.brand_icon_lbl.setPixmap(pm)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(1)
        brand_name = QLabel(APP_NAME, self.sidebar)
        brand_name.setObjectName("SidebarBrandName")
        brand_slogan = QLabel(APP_SLOGAN, self.sidebar)
        brand_slogan.setObjectName("SidebarSlogan")
        brand_text_col.addWidget(brand_name)
        brand_text_col.addWidget(brand_slogan)

        brand_row.addWidget(self.brand_icon_lbl)
        brand_row.addLayout(brand_text_col, 1)
        sb_layout.addLayout(brand_row)

        # Update check state
        self._available_update: Optional[UpdateInfo] = None
        self._update_worker: Optional[UpdateCheckWorker] = None

        # Primary 5 Top Nav Buttons (exact requested order: Home -> Tests -> My lessons -> New lesson -> Statistics)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._nav_icons = {
            self.TAB_HOME: "home",
            self.TAB_TESTS: "tests",
            self.TAB_LESSONS: "lessons",
            self.TAB_NEW_LESSON: "new_lesson",
            self.TAB_STATISTICS: "statistics",
            self.TAB_SETTINGS: "settings",
        }
        for tab_id in (
            self.TAB_HOME,
            self.TAB_TESTS,
            self.TAB_LESSONS,
            self.TAB_NEW_LESSON,
            self.TAB_STATISTICS,
        ):
            btn = self._create_nav_button(tab_id)
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)

        # Discrete in-app update notification badge above Settings/version (hidden until newer release detected)
        self.update_badge_btn = QPushButton(self.sidebar)
        self.update_badge_btn.setProperty("role", "success")
        self.update_badge_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_badge_btn.setIconSize(icon_size(14))
        self.update_badge_btn.setStyleSheet("padding: 7px 12px; font-size: 12px; text-align: left;")
        self.update_badge_btn.clicked.connect(self.open_update_dialog)
        self.update_badge_btn.setVisible(False)
        sb_layout.addWidget(self.update_badge_btn)

        # Settings pinned to bottom of sidebar + Version label
        settings_btn = self._create_nav_button(self.TAB_SETTINGS)
        sb_layout.addWidget(settings_btn)

        sep = QFrame(self.sidebar)
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sb_layout.addSpacing(4)
        sb_layout.addWidget(sep)

        self.version_lbl = QLabel(APP_VERSION_TAG, self.sidebar)
        self.version_lbl.setObjectName("SidebarVersion")
        sb_layout.addWidget(self.version_lbl)

        root_layout.addWidget(self.sidebar)

        # Right Content Stack
        content_host = QWidget(central)
        content_host.setObjectName("ContentHost")
        ch_layout = QVBoxLayout(content_host)
        ch_layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget(content_host)
        ch_layout.addWidget(self.stack)
        root_layout.addWidget(content_host, 1)

        # Instantiate all views
        self.home_view = HomeView(container, i18n, theme_manager, self)
        self.tests_view = TestsView(container, i18n, theme_manager, self)
        self.lessons_view = LessonsView(container, i18n, theme_manager, self)
        self.new_lesson_view = NewLessonView(container, i18n, theme_manager, self)
        self.statistics_view = StatisticsView(container, i18n, theme_manager, self)
        self.settings_view = SettingsView(container, i18n, theme_manager, self)
        self.learning_view = LearningView(container, i18n, theme_manager, self)
        self.exam_view = ExamView(container, i18n, theme_manager, self)
        self.practice_test_view = PracticeTestView(container, i18n, theme_manager, self)

        self._tab_widgets: dict[str, QWidget] = {
            self.TAB_HOME: self.home_view,
            self.TAB_TESTS: self.tests_view,
            self.TAB_LESSONS: self.lessons_view,
            self.TAB_NEW_LESSON: self.new_lesson_view,
            self.TAB_STATISTICS: self.statistics_view,
            self.TAB_SETTINGS: self.settings_view,
        }
        for w in (
            self.home_view,
            self.tests_view,
            self.lessons_view,
            self.new_lesson_view,
            self.statistics_view,
            self.settings_view,
            self.learning_view,
            self.exam_view,
            self.practice_test_view,
        ):
            self.stack.addWidget(w)

        # Connect navigation & cross-view signals
        self.home_view.open_new_lesson.connect(lambda: self.switch_tab(self.TAB_NEW_LESSON))
        self.home_view.open_all_lessons.connect(lambda: self.switch_tab(self.TAB_LESSONS))
        self.home_view.continue_learning.connect(self._on_home_continue_learning)
        self.home_view.continue_exam.connect(self.open_exam_mode)
        self.home_view.edit_lesson_requested.connect(self._on_home_edit_lesson)

        self.tests_view.start_practice_test.connect(self.open_practice_test_mode)

        self.lessons_view.open_new_lesson.connect(lambda: self.switch_tab(self.TAB_NEW_LESSON))
        self.lessons_view.start_learning.connect(self.open_learning_mode)
        self.lessons_view.start_exam.connect(self.open_exam_mode)
        self.lessons_view.lessons_changed.connect(self._refresh_dashboards)

        self.new_lesson_view.lesson_created.connect(self._on_lesson_created)

        self.learning_view.back_requested.connect(lambda: self.switch_tab(self.TAB_LESSONS))
        self.learning_view.proceed_to_exam.connect(self.open_exam_mode)
        self.learning_view.activity_ping.connect(self._mark_user_active)
        self.learning_view.progress_updated.connect(self._refresh_dashboards)

        self.exam_view.back_requested.connect(lambda: self.switch_tab(self.TAB_LESSONS))
        self.exam_view.repeat_learning_requested.connect(self._on_repeat_passed_learning)
        self.exam_view.activity_ping.connect(self._mark_user_active)
        self.exam_view.progress_updated.connect(self._refresh_dashboards)

        self.practice_test_view.back_requested.connect(lambda: self.switch_tab(self.TAB_TESTS))
        self.practice_test_view.activity_ping.connect(self._mark_user_active)
        self.practice_test_view.progress_updated.connect(self._refresh_dashboards)

        self.settings_view.database_restored.connect(self._on_database_restored)
        self.settings_view.check_updates_requested.connect(lambda: self.check_for_updates(manual=True))
        self.settings_view.open_update_dialog_requested.connect(self.open_update_dialog)

        self.i18n.language_changed.connect(self._retranslate)
        self.theme_manager.theme_changed.connect(self._apply_theme)

        self._active_tab = self.TAB_HOME
        self._retranslate()
        self._apply_theme()
        self.switch_tab(self.TAB_HOME)

        # Schedule silent background update check shortly after launch (skipped in headless/test runs)
        if (
            os.environ.get("QT_QPA_PLATFORM") != "offscreen"
            and os.environ.get("NOVIVOCA_DISABLE_AUTO_UPDATE") != "1"
            and self.container.settings_repo.get_bool(SETTING_AUTO_CHECK_UPDATES, default=True)
        ):
            QTimer.singleShot(2000, lambda: self.check_for_updates(manual=False))

    def _create_nav_button(self, tab_id: str) -> QPushButton:
        btn = QPushButton(self.sidebar)
        btn.setProperty("role", "nav")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setIconSize(icon_size(18))
        btn.clicked.connect(lambda _checked=False, tid=tab_id: self.switch_tab(tid))
        self._nav_buttons[tab_id] = btn
        return btn

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.theme_manager.style_window(self)

    def bring_to_front(self) -> None:
        """Restore and focus the main window when a second instance signals activation."""
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        super().changeEvent(event)
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.WindowStateChange):
            is_min = bool(self.windowState() & Qt.WindowState.WindowMinimized)
            is_active = self.isActiveWindow() and not is_min
            self._window_focused = is_active
            self.exam_view.set_clock_paused(not is_active)
            self.practice_test_view.set_clock_paused(not is_active)
            if not is_active:
                self._flush_active_seconds()
                self.exam_view.flush_draft_answers()
            else:
                self._mark_user_active()

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        self._stop_study_session()
        self.exam_view.stop_active_exam_timer()
        self.practice_test_view.stop_timer()
        if self._update_worker is not None and self._update_worker.isRunning():
            self._update_worker.quit()
            self._update_worker.wait(1000)
        self.container.db.checkpoint()
        super().closeEvent(event)

    # --- Active Study Time Measurement (Section 20) ---

    def _start_study_session(self, lesson_id: int, stage: str) -> None:
        self._stop_study_session()
        self._active_session_id = self.container.stats_service.start_study_session(lesson_id, stage)
        self._active_stage = stage
        self._pending_active_seconds = 0
        self._last_activity_ts = time.monotonic()

    def _flush_active_seconds(self) -> None:
        if self._active_session_id is not None and self._pending_active_seconds > 0:
            self.container.stats_service.add_active_seconds(
                self._active_session_id,
                self._pending_active_seconds,
            )
            self._pending_active_seconds = 0

    def _stop_study_session(self) -> None:
        if self._active_session_id is not None:
            self._flush_active_seconds()
            self.container.stats_service.end_study_session(self._active_session_id)
            self._active_session_id = None
            self._active_stage = None

    def _mark_user_active(self) -> None:
        self._last_activity_ts = time.monotonic()

    def _on_study_timer_tick(self) -> None:
        if self._active_session_id is None:
            return
        cur_w = self.stack.currentWidget()
        if cur_w not in (self.learning_view, self.exam_view, self.practice_test_view):
            return
        if not self._window_focused:
            return
        idle_for = time.monotonic() - self._last_activity_ts
        if idle_for > IDLE_TIMEOUT_SECONDS:
            self.exam_view.set_clock_paused(True)
            self.practice_test_view.set_clock_paused(True)
            self._flush_active_seconds()
            return
        self.exam_view.set_clock_paused(False)
        self.practice_test_view.set_clock_paused(False)
        self._pending_active_seconds += 1
        if self._pending_active_seconds >= 15:
            self._flush_active_seconds()

    # --- Navigation ---

    def _update_nav_highlight(self, active_tab: str) -> None:
        p = self.theme_manager.palette
        for tid, btn in self._nav_buttons.items():
            is_act = tid == active_tab
            btn.setProperty("active", "true" if is_act else "false")
            icon_col = (p.accent_light if p.is_dark else p.accent) if is_act else p.text_secondary
            btn.setIcon(make_icon(self._nav_icons[tid], icon_col, 18))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def switch_tab(self, tab_id: str) -> None:
        # Leave Learning, Exam, or Practice Test cleanly, flushing active study time & exam drafts
        self._stop_study_session()
        self.exam_view.stop_active_exam_timer()
        self.practice_test_view.stop_timer()

        self._active_tab = tab_id
        self._update_nav_highlight(tab_id)

        widget = self._tab_widgets[tab_id]
        self.stack.setCurrentWidget(widget)

        if tab_id == self.TAB_HOME:
            self.home_view.refresh()
        elif tab_id == self.TAB_TESTS:
            self.tests_view.refresh()
        elif tab_id == self.TAB_LESSONS:
            self.lessons_view.refresh()
        elif tab_id == self.TAB_NEW_LESSON:
            self.new_lesson_view.reset_wizard()
        elif tab_id == self.TAB_STATISTICS:
            self.statistics_view.refresh()
        elif tab_id == self.TAB_SETTINGS:
            self.settings_view.sync_from_settings()

    def open_learning_mode(self, lesson_id: int, practice_mode: bool = False) -> None:
        self.exam_view.stop_active_exam_timer()
        self.practice_test_view.stop_timer()
        self._active_tab = self.TAB_LESSONS
        self._update_nav_highlight(self.TAB_LESSONS)
        self.learning_view.load_lesson(lesson_id, practice_mode=practice_mode)
        self.stack.setCurrentWidget(self.learning_view)
        self._start_study_session(lesson_id, STAGE_LEARNING)

    def open_exam_mode(self, lesson_id: int) -> None:
        self._stop_study_session()
        self.practice_test_view.stop_timer()
        self._active_tab = self.TAB_LESSONS
        self._update_nav_highlight(self.TAB_LESSONS)
        self.exam_view.load_lesson(lesson_id)
        self.stack.setCurrentWidget(self.exam_view)
        self._start_study_session(lesson_id, STAGE_EXAM)

    def open_practice_test_mode(self, mode_key: str) -> None:
        self._stop_study_session()
        self.exam_view.stop_active_exam_timer()
        self._active_tab = self.TAB_TESTS
        self._update_nav_highlight(self.TAB_TESTS)
        record = self.practice_test_view.load_mode(mode_key)
        self.stack.setCurrentWidget(self.practice_test_view)
        session_lesson_id = record.lesson_id or (record.questions[0].lesson_id if record.questions else None)
        if session_lesson_id is not None:
            self._start_study_session(session_lesson_id, STAGE_EXAM)

    def _on_repeat_passed_learning(self, lesson_id: int) -> None:
        self.container.learning_engine.start_practice_session(lesson_id)
        self.open_learning_mode(lesson_id, practice_mode=True)

    def _on_home_continue_learning(self, lesson_id: int, is_passed_repeat: bool) -> None:
        summary = self.container.lesson_repo.get_summary(lesson_id)
        if summary is None:
            return
        if is_passed_repeat and summary.status == STATUS_PASSED:
            self._on_repeat_passed_learning(lesson_id)
            return
        self.open_learning_mode(lesson_id, practice_mode=False)

    # --- In-App Update Checking & Notification (v1.1.0) ---

    def check_for_updates(self, manual: bool = False) -> None:
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if manual:
            self.settings_view.set_update_checking(True)
        self._update_worker = UpdateCheckWorker(self.container.update_service, self)
        self._update_worker.finished_check.connect(
            lambda result, is_manual=manual: self._on_update_check_done(result, is_manual)
        )
        self._update_worker.start()

    def _on_update_check_done(self, result: UpdateCheckResult, manual: bool) -> None:
        self.settings_view.set_update_result(result)
        if result.status == "update_available" and result.info is not None:
            self._available_update = result.info
            skipped = self.container.settings_repo.get(SETTING_SKIPPED_UPDATE_VERSION, "")
            if manual or skipped != result.info.latest_version:
                self._refresh_update_badge()
            if manual:
                self.open_update_dialog()
        else:
            if result.status == "up_to_date":
                self._available_update = None
                self.update_badge_btn.setVisible(False)

    def _refresh_update_badge(self) -> None:
        if self._available_update is None:
            self.update_badge_btn.setVisible(False)
            return
        self.update_badge_btn.setText(
            "  " + self.i18n.t("update.sidebar_badge", version=self._available_update.tag_name)
        )
        self.update_badge_btn.setIcon(make_icon("sparkles", "#FFFFFF", 14))
        self.update_badge_btn.setVisible(True)

    def open_update_dialog(self) -> None:
        if self._available_update is None:
            return
        dlg = UpdateDialog(self.container, self.i18n, self.theme_manager, self._available_update, self)
        dlg.restart_requested.connect(self._close_for_update)
        dlg.exec()
        # Hide sidebar badge if user chose "Skip this version"
        skipped = self.container.settings_repo.get(SETTING_SKIPPED_UPDATE_VERSION, "")
        if self._available_update and skipped == self._available_update.latest_version:
            self.update_badge_btn.setVisible(False)

    def _close_for_update(self) -> None:
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _on_home_edit_lesson(self, lesson_id: int) -> None:
        self.switch_tab(self.TAB_LESSONS)
        self.lessons_view.open_lesson_edit(lesson_id)

    def _on_lesson_created(self, _lesson_id: int) -> None:
        self.switch_tab(self.TAB_LESSONS)

    def _refresh_dashboards(self) -> None:
        if self.stack.currentWidget() == self.home_view:
            self.home_view.refresh()
        elif self.stack.currentWidget() == self.lessons_view:
            self.lessons_view.refresh()

    def _on_database_restored(self) -> None:
        self.home_view.refresh()
        self.tests_view.refresh()
        self.lessons_view.refresh()
        self.statistics_view.refresh()
        self.new_lesson_view.reset_wizard()

    def _apply_theme(self, _palette=None) -> None:
        self.theme_manager.style_window(self)
        self._update_nav_highlight(self._active_tab)
        if self._available_update is not None and self.update_badge_btn.isVisible():
            self._refresh_update_badge()

    def _retranslate(self, _lang: str = "") -> None:
        t = self.i18n.t
        self._nav_buttons[self.TAB_HOME].setText("  " + t("nav.home"))
        self._nav_buttons[self.TAB_TESTS].setText("  " + t("nav.tests"))
        self._nav_buttons[self.TAB_LESSONS].setText("  " + t("nav.lessons"))
        self._nav_buttons[self.TAB_NEW_LESSON].setText("  " + t("nav.new_lesson"))
        self._nav_buttons[self.TAB_STATISTICS].setText("  " + t("nav.statistics"))
        self._nav_buttons[self.TAB_SETTINGS].setText("  " + t("nav.settings"))
        if self._available_update is not None and self.update_badge_btn.isVisible():
            self._refresh_update_badge()
