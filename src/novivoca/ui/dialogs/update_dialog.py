"""Background update check/download workers and styled in-app UpdateDialog."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from novivoca.config.constants import SETTING_SKIPPED_UPDATE_VERSION
from novivoca.core.container import AppContainer
from novivoca.core.update_service import (
    UpdateService,
    is_frozen_install,
    is_git_source_checkout,
)
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import UpdateCheckResult, UpdateInfo
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import StyledDialog
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap


class UpdateCheckWorker(QThread):
    """Non-blocking background worker checking GitHub Releases."""

    finished_check = Signal(object)  # emits UpdateCheckResult

    def __init__(self, update_service: UpdateService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._service = update_service

    def run(self) -> None:
        result = self._service.check_for_updates()
        self.finished_check.emit(result)


class UpdateInstallerWorker(QThread):
    """Downloads and SHA-256 verifies the installer (or pulls git update in source mode)."""

    progress_changed = Signal(int, int)  # downloaded_bytes, total_bytes
    stage_changed = Signal(str)          # i18n key
    succeeded_installer = Signal(str)    # local installer path
    succeeded_git = Signal()
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        update_service: UpdateService,
        info: UpdateInfo,
        use_git_mode: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = update_service
        self._info = info
        self._use_git_mode = use_git_mode
        self._cancel_requested = False

    def request_cancel(self) -> None:
        self._cancel_requested = True

    def run(self) -> None:
        try:
            self.stage_changed.emit("update.dialog.verifying")
            # Always create a safety SQLite backup before updating!
            self._service.create_pre_update_backup(self._info.latest_version)

            if self._use_git_mode:
                self.stage_changed.emit("update.dialog.git_pulling")
                ok, output = self._service.pull_git_update()
                if not ok:
                    self.failed.emit(output or "git pull failed")
                    return
                self.succeeded_git.emit()
                return

            installer_path = self._service.download_installer(
                self._info,
                progress_cb=lambda d, tot: self.progress_changed.emit(d, tot),
                cancel_check=lambda: self._cancel_requested,
            )
            self.succeeded_installer.emit(str(installer_path))
        except InterruptedError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


def _fmt_mb(num_bytes: int) -> str:
    return f"{num_bytes / (1024 * 1024):.1f} MB"


class UpdateDialog(StyledDialog):
    """In-app dialog displaying release changelog and performing verified updates."""

    restart_requested = Signal()  # emitted when app should close to launch installer or restart

    def __init__(
        self,
        container: AppContainer,
        i18n: TranslationManager,
        theme_manager: ThemeManager,
        info: UpdateInfo,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(theme_manager, parent)
        self._container = container
        self._i18n = i18n
        self._info = info
        self._worker: UpdateInstallerWorker | None = None
        self._use_git_mode = is_git_source_checkout() and not is_frozen_install()

        t = i18n.t
        p = theme_manager.palette

        self.setWindowTitle(t("update.dialog.title", version=info.tag_name))
        self.setMinimumSize(560, 440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        # Header
        top = QHBoxLayout()
        top.setSpacing(12)
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(render_svg_pixmap("sparkles", p.accent_light if p.is_dark else p.accent, 26))
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title_lbl = QLabel(t("update.dialog.title", version=info.tag_name), self)
        title_lbl.setStyleSheet("font-size: 18px; font-weight: 700;")
        sub_lbl = QLabel(
            t(
                "update.dialog.subtitle",
                current=f"v{info.current_version}",
                latest=info.tag_name,
            ),
            self,
        )
        sub_lbl.setProperty("role", "muted")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        top.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignTop)
        top.addLayout(title_col, 1)
        layout.addLayout(top)

        # Changelog notes
        notes_lbl = QLabel(t("update.dialog.changelog_lbl"), self)
        notes_lbl.setStyleSheet("font-weight: 600;")
        self.notes_box = QPlainTextEdit(self)
        self.notes_box.setReadOnly(True)
        self.notes_box.setPlainText(info.release_notes or t("update.dialog.no_notes"))
        self.notes_box.setMinimumHeight(170)
        self.notes_box.setStyleSheet(
            f"background-color: {p.bg_surface_alt}; color: {p.text_primary}; "
            f"border: 1px solid {p.border}; border-radius: 8px; padding: 10px;"
        )
        layout.addWidget(notes_lbl)
        layout.addWidget(self.notes_box, 1)

        # Automatic backup reassurance banner
        backup_banner = QFrame(self)
        backup_banner.setProperty("role", "banner_info")
        bb_l = QHBoxLayout(backup_banner)
        bb_l.setContentsMargins(14, 10, 14, 10)
        bb_l.setSpacing(10)
        sh_icon = QLabel(self)
        sh_icon.setPixmap(render_svg_pixmap("shield", p.accent_light if p.is_dark else p.accent, 18))
        bb_lbl = QLabel(t("update.dialog.backup_note"), self)
        bb_lbl.setWordWrap(True)
        bb_l.addWidget(sh_icon)
        bb_l.addWidget(bb_lbl, 1)
        layout.addWidget(backup_banner)

        # Progress bar & status line (visible during download/install)
        self.status_lbl = QLabel(self)
        self.status_lbl.setProperty("role", "muted")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setVisible(False)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setVisible(False)

        layout.addWidget(self.status_lbl)
        layout.addWidget(self.progress_bar)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.skip_btn = QPushButton(t("update.dialog.skip_btn"), self)
        self.skip_btn.setProperty("role", "ghost")
        self.skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.skip_btn.clicked.connect(self._on_skip_version)

        self.github_btn = QPushButton(t("update.dialog.open_github_btn"), self)
        self.github_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.github_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(info.release_url)))

        self.remind_btn = QPushButton(t("update.dialog.remind_btn"), self)
        self.remind_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remind_btn.clicked.connect(self._on_cancel_or_close)

        primary_label = (
            t("update.dialog.git_update_btn")
            if self._use_git_mode
            else t("update.dialog.download_btn")
        )
        self.install_btn = QPushButton(primary_label, self)
        self.install_btn.setProperty("role", "primary")
        self.install_btn.setIcon(make_icon("download", "#FFFFFF", 14))
        self.install_btn.setIconSize(icon_size(14))
        self.install_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.install_btn.clicked.connect(self._on_start_update)
        if not self._use_git_mode and not info.installer_url:
            self.install_btn.setEnabled(False)

        btn_row.addWidget(self.skip_btn)
        btn_row.addWidget(self.github_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.remind_btn)
        btn_row.addWidget(self.install_btn)
        layout.addLayout(btn_row)

    def _on_skip_version(self) -> None:
        self._container.settings_repo.set(SETTING_SKIPPED_UPDATE_VERSION, self._info.latest_version)
        self.reject()

    def _on_cancel_or_close(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            return
        self.reject()

    def _on_start_update(self) -> None:
        t = self._i18n.t
        self.install_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.remind_btn.setText(t("common.cancel"))
        self.status_lbl.setVisible(True)
        self.progress_bar.setVisible(True)
        if self._use_git_mode:
            self.progress_bar.setRange(0, 0)  # indeterminate spinner bar
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

        self._worker = UpdateInstallerWorker(
            self._container.update_service,
            self._info,
            use_git_mode=self._use_git_mode,
            parent=self,
        )
        self._worker.stage_changed.connect(lambda key: self.status_lbl.setText(self._i18n.t(key)))
        self._worker.progress_changed.connect(self._on_download_progress)
        self._worker.succeeded_installer.connect(self._on_installer_ready)
        self._worker.succeeded_git.connect(self._on_git_updated)
        self._worker.failed.connect(self._on_update_failed)
        self._worker.cancelled.connect(self._on_update_cancelled)
        self._worker.start()

    def _on_download_progress(self, done: int, total: int) -> None:
        if total > 0:
            pct = min(100, int((done / total) * 100))
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_lbl.setText(
                self._i18n.t("update.dialog.downloading", done=_fmt_mb(done), total=_fmt_mb(total))
            )
        else:
            self.progress_bar.setRange(0, 0)
            self.status_lbl.setText(
                self._i18n.t("update.dialog.downloading", done=_fmt_mb(done), total="...")
            )

    def _on_installer_ready(self, path_str: str) -> None:
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.status_lbl.setText(self._i18n.t("update.dialog.launching"))
        try:
            self._container.update_service.launch_installer(Path(path_str))
            self.accept()
            self.restart_requested.emit()
        except Exception as exc:
            self._on_update_failed(str(exc))

    def _on_git_updated(self) -> None:
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.status_lbl.setText(self._i18n.t("update.dialog.git_done"))
        self._container.update_service.relaunch_source_app()
        self.accept()
        self.restart_requested.emit()

    def _on_update_failed(self, detail: str) -> None:
        t = self._i18n.t
        p = self._theme_manager.palette
        self.progress_bar.setVisible(False)
        self.status_lbl.setStyleSheet(f"color: {p.danger}; font-weight: 600;")
        self.status_lbl.setText(t("update.dialog.failed", detail=detail))
        self.install_btn.setEnabled(True)
        self.skip_btn.setEnabled(True)
        self.remind_btn.setText(t("common.close"))

    def _on_update_cancelled(self) -> None:
        t = self._i18n.t
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(t("update.dialog.cancelled"))
        self.install_btn.setEnabled(True)
        self.skip_btn.setEnabled(True)
        self.remind_btn.setText(t("update.dialog.remind_btn"))
