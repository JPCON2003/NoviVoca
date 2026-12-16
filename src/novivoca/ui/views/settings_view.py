"""Settings (Ustawienia) view for UI language, default languages, theme, sounds, backups, and About."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from novivoca import APP_NAME, APP_SLOGAN, APP_VERSION_TAG, REPO_URL
from novivoca.config.constants import (
    SETTING_AUTO_CHECK_UPDATES,
    SETTING_DEFAULT_FOREIGN_LANG,
    SETTING_DEFAULT_NATIVE_LANG,
    SETTING_SOUNDS_ENABLED,
)
from novivoca.config.paths import get_branding_dir
from novivoca.core.container import AppContainer
from novivoca.i18n.manager import TranslationManager
from novivoca.models.domain import UpdateCheckResult, UpdateInfo
from novivoca.theme.manager import ThemeManager
from novivoca.ui.dialogs.confirm_dialog import show_confirm_dialog, show_message_dialog
from novivoca.ui.icons import icon_size, make_icon, render_svg_pixmap
from novivoca.ui.widgets.cards import SectionCard
from novivoca.ui.widgets.language_selector import LanguageSelector


class SettingsView(QWidget):
    """Tab 5: Application Settings & Backup/Restore."""

    database_restored = Signal()
    check_updates_requested = Signal()
    open_update_dialog_requested = Signal()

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
        self._last_update_result: UpdateCheckResult | None = None
        self._checking_updates = False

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

        # Header (unified 4px spacing)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title_lbl = QLabel()
        self.title_lbl.setProperty("role", "page_title")
        self.subtitle_lbl = QLabel()
        self.subtitle_lbl.setProperty("role", "page_subtitle")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        root.addLayout(title_col)

        # Section 1: UI Language & Default Lesson Languages
        self.lang_card = SectionCard()
        ui_row = QHBoxLayout()
        ui_info = QVBoxLayout()
        ui_info.setSpacing(2)
        self.ui_lang_lbl = QLabel()
        self.ui_lang_lbl.setStyleSheet("font-weight: 600;")
        self.ui_lang_desc = QLabel()
        self.ui_lang_desc.setProperty("role", "muted")
        self.ui_lang_desc.setWordWrap(True)
        ui_info.addWidget(self.ui_lang_lbl)
        ui_info.addWidget(self.ui_lang_desc)

        self.btn_pl = QPushButton("Polski")
        self.btn_pl.setProperty("role", "segmented")
        self.btn_pl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pl.clicked.connect(lambda: self._i18n.set_language("pl"))

        self.btn_en = QPushButton("English")
        self.btn_en.setProperty("role", "segmented")
        self.btn_en.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_en.clicked.connect(lambda: self._i18n.set_language("en"))

        ui_row.addLayout(ui_info, 1)
        ui_row.addWidget(self.btn_pl)
        ui_row.addWidget(self.btn_en)
        self.lang_card.body_layout.addLayout(ui_row)

        def_row = QHBoxLayout()
        def_row.setSpacing(18)

        n_col = QVBoxLayout()
        n_col.setSpacing(6)
        self.def_native_lbl = QLabel()
        self.def_native_lbl.setStyleSheet("font-weight: 600;")
        self.def_native_sel = LanguageSelector(container.language_repo, i18n)
        n_col.addWidget(self.def_native_lbl)
        n_col.addWidget(self.def_native_sel)

        f_col = QVBoxLayout()
        f_col.setSpacing(6)
        self.def_foreign_lbl = QLabel()
        self.def_foreign_lbl.setStyleSheet("font-weight: 600;")
        self.def_foreign_sel = LanguageSelector(container.language_repo, i18n)
        f_col.addWidget(self.def_foreign_lbl)
        f_col.addWidget(self.def_foreign_sel)

        self.save_langs_btn = QPushButton()
        self.save_langs_btn.setProperty("role", "primary")
        self.save_langs_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_langs_btn.clicked.connect(self._save_default_languages)

        def_row.addLayout(n_col, 1)
        def_row.addLayout(f_col, 1)
        def_row.addWidget(self.save_langs_btn, 0, Qt.AlignmentFlag.AlignBottom)
        self.lang_card.body_layout.addLayout(def_row)

        self.def_langs_note = QLabel()
        self.def_langs_note.setProperty("role", "muted")
        self.def_langs_note.setWordWrap(True)
        self.lang_card.body_layout.addWidget(self.def_langs_note)
        root.addWidget(self.lang_card)

        # Section 2: Appearance / Theme
        self.theme_card = SectionCard()
        th_row = QHBoxLayout()
        th_info = QVBoxLayout()
        th_info.setSpacing(2)
        self.theme_lbl = QLabel()
        self.theme_lbl.setStyleSheet("font-weight: 600;")
        self.theme_desc = QLabel()
        self.theme_desc.setProperty("role", "muted")
        self.theme_desc.setWordWrap(True)
        th_info.addWidget(self.theme_lbl)
        th_info.addWidget(self.theme_desc)

        self.btn_light = QPushButton()
        self.btn_light.setProperty("role", "segmented")
        self.btn_light.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_light.clicked.connect(lambda: self._theme.set_mode("light"))

        self.btn_dark = QPushButton()
        self.btn_dark.setProperty("role", "segmented")
        self.btn_dark.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dark.clicked.connect(lambda: self._theme.set_mode("dark"))

        self.btn_system = QPushButton()
        self.btn_system.setProperty("role", "segmented")
        self.btn_system.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_system.clicked.connect(lambda: self._theme.set_mode("system"))

        th_row.addLayout(th_info, 1)
        th_row.addWidget(self.btn_light)
        th_row.addWidget(self.btn_dark)
        th_row.addWidget(self.btn_system)
        self.theme_card.body_layout.addLayout(th_row)
        root.addWidget(self.theme_card)

        # Section 3: Sounds
        self.sound_card = SectionCard()
        self.sound_chk = QCheckBox()
        self.sound_chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sound_chk.toggled.connect(self._on_sound_toggled)
        self.sound_card.body_layout.addWidget(self.sound_chk)
        root.addWidget(self.sound_card)

        # Section 4: Local Data & Backups
        self.data_card = SectionCard()

        offline_banner = QFrame()
        offline_banner.setProperty("role", "banner_info")
        ob_l = QHBoxLayout(offline_banner)
        ob_l.setContentsMargins(14, 10, 14, 10)
        ob_l.setSpacing(10)
        self.offline_icon = QLabel()
        self.offline_lbl = QLabel()
        self.offline_lbl.setWordWrap(True)
        ob_l.addWidget(self.offline_icon)
        ob_l.addWidget(self.offline_lbl, 1)
        self.data_card.body_layout.addWidget(offline_banner)

        path_row = QHBoxLayout()
        self.db_path_title = QLabel()
        self.db_path_title.setStyleSheet("font-weight: 600;")
        self.db_path_val = QLabel(str(container.db_path))
        self.db_path_val.setProperty("role", "muted")
        self.db_path_val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.db_path_val.setWordWrap(True)
        path_row.addWidget(self.db_path_title)
        path_row.addWidget(self.db_path_val, 1)
        self.data_card.body_layout.addLayout(path_row)

        data_btns = QHBoxLayout()
        data_btns.setSpacing(10)
        self.backup_btn = QPushButton()
        self.backup_btn.setProperty("role", "primary")
        self.backup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.backup_btn.clicked.connect(self._create_backup)

        self.restore_btn = QPushButton()
        self.restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restore_btn.clicked.connect(self._restore_backup)

        self.open_folder_btn = QPushButton()
        self.open_folder_btn.setProperty("role", "ghost")
        self.open_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_folder_btn.clicked.connect(self._open_data_folder)

        data_btns.addWidget(self.backup_btn)
        data_btns.addWidget(self.restore_btn)
        data_btns.addWidget(self.open_folder_btn)
        data_btns.addStretch(1)
        self.data_card.body_layout.addLayout(data_btns)
        root.addWidget(self.data_card)

        # Section 5: Updates (v1.1.0)
        self.updates_card = SectionCard()
        upd_top = QHBoxLayout()
        upd_info = QVBoxLayout()
        upd_info.setSpacing(3)
        self.upd_current_lbl = QLabel()
        self.upd_current_lbl.setStyleSheet("font-weight: 600;")
        self.upd_status_lbl = QLabel()
        self.upd_status_lbl.setProperty("role", "muted")
        self.upd_status_lbl.setWordWrap(True)
        upd_info.addWidget(self.upd_current_lbl)
        upd_info.addWidget(self.upd_status_lbl)

        self.check_upd_btn = QPushButton()
        self.check_upd_btn.setProperty("role", "primary")
        self.check_upd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_upd_btn.clicked.connect(self.check_updates_requested.emit)

        self.view_upd_btn = QPushButton()
        self.view_upd_btn.setProperty("role", "success")
        self.view_upd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.view_upd_btn.clicked.connect(self.open_update_dialog_requested.emit)
        self.view_upd_btn.setVisible(False)

        upd_top.addLayout(upd_info, 1)
        upd_top.addWidget(self.view_upd_btn)
        upd_top.addWidget(self.check_upd_btn)
        self.updates_card.body_layout.addLayout(upd_top)

        self.auto_upd_chk = QCheckBox()
        self.auto_upd_chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.auto_upd_chk.toggled.connect(self._on_auto_update_toggled)
        self.updates_card.body_layout.addWidget(self.auto_upd_chk)
        root.addWidget(self.updates_card)

        # Section 6: About Application
        self.about_card = SectionCard()
        about_top = QHBoxLayout()
        about_top.setSpacing(20)
        self.about_logo_lbl = QLabel()
        about_meta = QVBoxLayout()
        about_meta.setSpacing(4)
        self.about_name_lbl = QLabel(f"{APP_NAME}  {APP_VERSION_TAG}")
        self.about_name_lbl.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.about_slogan_lbl = QLabel(APP_SLOGAN)
        self.about_slogan_lbl.setProperty("role", "muted")
        self.about_desc_lbl = QLabel()
        self.about_desc_lbl.setWordWrap(True)
        self.about_libs_lbl = QLabel()
        self.about_libs_lbl.setProperty("role", "muted")
        self.about_libs_lbl.setWordWrap(True)

        repo_row = QHBoxLayout()
        self.about_repo_lbl = QLabel()
        self.about_repo_lbl.setStyleSheet("font-weight: 600;")
        self.about_repo_link = QLabel(f'<a href="{REPO_URL}">{REPO_URL}</a>')
        self.about_repo_link.setOpenExternalLinks(True)
        repo_row.addWidget(self.about_repo_lbl)
        repo_row.addWidget(self.about_repo_link)
        repo_row.addStretch(1)

        about_meta.addWidget(self.about_name_lbl)
        about_meta.addWidget(self.about_slogan_lbl)
        about_meta.addSpacing(4)
        about_meta.addWidget(self.about_desc_lbl)
        about_meta.addLayout(repo_row)
        about_meta.addWidget(self.about_libs_lbl)

        about_top.addWidget(self.about_logo_lbl, 0, Qt.AlignmentFlag.AlignTop)
        about_top.addLayout(about_meta, 1)
        self.about_card.body_layout.addLayout(about_top)
        root.addWidget(self.about_card)

        root.addStretch(1)

        self._i18n.language_changed.connect(self._retranslate)
        self._theme.theme_changed.connect(self._apply_theme)
        self.sync_from_settings()
        self._retranslate()
        self._apply_theme()

    def sync_from_settings(self) -> None:
        sr = self._container.settings_repo
        self.def_native_sel.reload_languages(preserve_code=sr.get(SETTING_DEFAULT_NATIVE_LANG, "pl"))
        self.def_foreign_sel.reload_languages(preserve_code=sr.get(SETTING_DEFAULT_FOREIGN_LANG, "en"))
        self.sound_chk.blockSignals(True)
        self.sound_chk.setChecked(sr.get_bool(SETTING_SOUNDS_ENABLED, default=True))
        self.sound_chk.blockSignals(False)
        self.auto_upd_chk.blockSignals(True)
        self.auto_upd_chk.setChecked(sr.get_bool(SETTING_AUTO_CHECK_UPDATES, default=True))
        self.auto_upd_chk.blockSignals(False)
        self._update_segmented_states()

    def _update_segmented_states(self) -> None:
        lang = self._i18n.language
        for btn, active in ((self.btn_pl, lang == "pl"), (self.btn_en, lang == "en")):
            btn.setProperty("active", "true" if active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        mode = self._theme.mode
        for btn, active in (
            (self.btn_light, mode == "light"),
            (self.btn_dark, mode == "dark"),
            (self.btn_system, mode == "system"),
        ):
            btn.setProperty("active", "true" if active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _save_default_languages(self) -> None:
        t = self._i18n.t
        src = self.def_native_sel.resolve_language()
        dst = self.def_foreign_sel.resolve_language()
        if src is None or dst is None:
            show_message_dialog(
                self,
                self._theme,
                t("common.warning"),
                t("wizard.err.custom_lang_empty"),
                ok_text=t("common.ok"),
                kind="warning",
            )
            return
        if src.id == dst.id:
            show_message_dialog(
                self,
                self._theme,
                t("common.warning"),
                t("settings.default_langs_same_err"),
                ok_text=t("common.ok"),
                kind="warning",
            )
            return

        self._container.settings_repo.set(SETTING_DEFAULT_NATIVE_LANG, src.code)
        self._container.settings_repo.set(SETTING_DEFAULT_FOREIGN_LANG, dst.code)
        show_message_dialog(
            self,
            self._theme,
            t("common.success"),
            t("settings.default_langs_note"),
            ok_text=t("common.ok"),
            kind="success",
        )

    def _on_sound_toggled(self, checked: bool) -> None:
        self._container.settings_repo.set(SETTING_SOUNDS_ENABLED, "true" if checked else "false")
        if checked:
            self._container.sound_service.play_correct()

    def _on_auto_update_toggled(self, checked: bool) -> None:
        self._container.settings_repo.set(SETTING_AUTO_CHECK_UPDATES, "true" if checked else "false")

    def set_update_checking(self, checking: bool) -> None:
        self._checking_updates = checking
        self.check_upd_btn.setEnabled(not checking)
        self._refresh_update_status_labels()

    def set_update_result(self, result: UpdateCheckResult) -> None:
        self._checking_updates = False
        self._last_update_result = result
        self.check_upd_btn.setEnabled(True)
        self._refresh_update_status_labels()

    def _refresh_update_status_labels(self) -> None:
        t = self._i18n.t
        p = self._theme.palette
        self.upd_current_lbl.setText(t("settings.updates.current", version=APP_VERSION_TAG))
        if self._checking_updates:
            self.upd_status_lbl.setStyleSheet("")
            self.upd_status_lbl.setText(t("settings.updates.checking"))
            self.view_upd_btn.setVisible(False)
            return
        res = self._last_update_result
        if res is None:
            self.upd_status_lbl.setStyleSheet("")
            self.upd_status_lbl.setText("")
            self.view_upd_btn.setVisible(False)
        elif res.status == "update_available" and res.info is not None:
            self.upd_status_lbl.setStyleSheet(f"color: {p.success}; font-weight: 600;")
            self.upd_status_lbl.setText(t("settings.updates.available", version=res.info.tag_name))
            self.view_upd_btn.setVisible(True)
        elif res.status == "up_to_date":
            self.upd_status_lbl.setStyleSheet(f"color: {p.success};")
            self.upd_status_lbl.setText(t("settings.updates.up_to_date", version=APP_VERSION_TAG))
            self.view_upd_btn.setVisible(False)
        elif res.status == "offline":
            self.upd_status_lbl.setStyleSheet("")
            self.upd_status_lbl.setText(t("settings.updates.offline"))
            self.view_upd_btn.setVisible(False)
        else:
            self.upd_status_lbl.setStyleSheet(f"color: {p.danger};")
            self.upd_status_lbl.setText(t("settings.updates.error", detail=res.error_detail))
            self.view_upd_btn.setVisible(False)

    def _create_backup(self) -> None:
        t = self._i18n.t
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            t("settings.backup.dialog_title"),
            f"NoviVoca_backup_{stamp}.db",
            "NoviVoca Backup (*.db *.sqlite);;All files (*.*)",
        )
        if not path_str:
            return
        saved = self._container.backup_service.create_backup(Path(path_str))
        show_message_dialog(
            self,
            self._theme,
            t("common.success"),
            t("settings.backup.success", path=str(saved)),
            ok_text=t("common.ok"),
            kind="success",
        )

    def _restore_backup(self) -> None:
        t = self._i18n.t
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            t("settings.restore.dialog_title"),
            "",
            "NoviVoca Backup (*.db *.sqlite);;All files (*.*)",
        )
        if not path_str:
            return

        src_path = Path(path_str)
        check = self._container.backup_service.validate_backup(src_path)
        if not check.is_valid:
            show_message_dialog(
                self,
                self._theme,
                t("common.error"),
                t("settings.restore.invalid", detail=check.detail or check.error_code),
                ok_text=t("common.ok"),
                kind="error",
            )
            return

        confirmed = show_confirm_dialog(
            self,
            self._theme,
            title=t("settings.restore.confirm_title"),
            body=t("settings.restore.confirm_body", lessons=check.lesson_count),
            confirm_text=t("settings.data.restore_btn"),
            cancel_text=t("common.cancel"),
            destructive=True,
        )
        if not confirmed:
            return

        res = self._container.backup_service.restore_backup(src_path)
        if not res.is_valid:
            show_message_dialog(
                self,
                self._theme,
                t("common.error"),
                t("settings.restore.invalid", detail=res.detail or res.error_code),
                ok_text=t("common.ok"),
                kind="error",
            )
            return

        self._i18n.reload_from_db()
        self._theme.reload_from_db()
        self.sync_from_settings()
        self.database_restored.emit()
        show_message_dialog(
            self,
            self._theme,
            t("common.success"),
            t("settings.restore.success"),
            ok_text=t("common.ok"),
            kind="success",
        )

    def _open_data_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._container.db_path.parent)))

    def _apply_theme(self, _palette=None) -> None:
        p = self._theme.palette
        self._update_segmented_states()
        self.offline_icon.setPixmap(render_svg_pixmap("shield", p.accent_light if p.is_dark else p.accent, 20))
        self.backup_btn.setIcon(make_icon("download", "#FFFFFF", 14))
        self.backup_btn.setIconSize(icon_size(14))
        self.restore_btn.setIcon(make_icon("upload", p.text_primary, 14))
        self.restore_btn.setIconSize(icon_size(14))
        self.open_folder_btn.setIcon(make_icon("folder", p.text_secondary, 14))
        self.open_folder_btn.setIconSize(icon_size(14))
        self.check_upd_btn.setIcon(make_icon("refresh", "#FFFFFF", 14))
        self.check_upd_btn.setIconSize(icon_size(14))
        self.view_upd_btn.setIcon(make_icon("sparkles", "#FFFFFF", 14))
        self.view_upd_btn.setIconSize(icon_size(14))
        self._refresh_update_status_labels()

        link_color = p.accent_light if p.is_dark else p.accent
        self.about_repo_link.setText(
            f'<a href="{REPO_URL}" style="color: {link_color}; text-decoration: none;">{REPO_URL}</a>'
        )

        logo_file = "logo_dark.png" if p.is_dark else "logo_light.png"
        logo_path = get_branding_dir() / logo_file
        if logo_path.exists():
            pm = QPixmap(str(logo_path)).scaledToWidth(210, Qt.TransformationMode.SmoothTransformation)
            self.about_logo_lbl.setPixmap(pm)

    def _retranslate(self, _lang: str = "") -> None:
        t = self._i18n.t
        self.title_lbl.setText(t("settings.title"))
        self.subtitle_lbl.setText(t("settings.subtitle"))

        self.lang_card.set_title(t("settings.sec.language"))
        self.ui_lang_lbl.setText(t("settings.ui_language"))
        self.ui_lang_desc.setText(t("settings.ui_language_desc"))
        self.def_native_lbl.setText(t("settings.default_native"))
        self.def_foreign_lbl.setText(t("settings.default_foreign"))
        self.def_langs_note.setText(t("settings.default_langs_note"))
        self.save_langs_btn.setText(t("common.save"))
        self.def_native_sel.reload_languages()
        self.def_foreign_sel.reload_languages()

        self.theme_card.set_title(t("settings.sec.appearance"))
        self.theme_lbl.setText(t("settings.theme.label"))
        self.theme_desc.setText(t("settings.theme.desc"))
        self.btn_light.setText(t("settings.theme.light"))
        self.btn_dark.setText(t("settings.theme.dark"))
        self.btn_system.setText(t("settings.theme.system"))

        self.sound_card.set_title(t("settings.sec.sounds"))
        self.sound_chk.setText(t("settings.sounds.enable"))

        self.data_card.set_title(t("settings.sec.data"))
        self.offline_lbl.setText(t("settings.data.offline_badge"))
        self.db_path_title.setText(t("settings.data.db_path"))
        self.backup_btn.setText(t("settings.data.backup_btn"))
        self.restore_btn.setText(t("settings.data.restore_btn"))
        self.open_folder_btn.setText(t("settings.data.open_folder_btn"))

        self.updates_card.set_title(t("settings.sec.updates"))
        self.check_upd_btn.setText(t("settings.updates.check_btn"))
        self.view_upd_btn.setText(t("settings.updates.open_dialog_btn"))
        self.auto_upd_chk.setText(t("settings.updates.auto_check"))
        self._refresh_update_status_labels()

        self.about_card.set_title(t("settings.sec.about"))
        self.about_desc_lbl.setText(t("settings.about.desc"))
        self.about_repo_lbl.setText(t("settings.about.repo"))
        self.about_libs_lbl.setText(t("settings.about.libs"))

        self._update_segmented_states()
