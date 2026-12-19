"""Settings panel the tray icon opens: language, theme, start at login."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from whirl import i18n
from whirl.i18n import _

AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "whirl.desktop"
SYSTEM_AUTOSTART = Path("/etc/xdg/autostart/whirl.desktop")  # what a distribution package installs
ENTRY = "[Desktop Entry]\nType=Application\nName=Whirl\nTryExec=whirl\nExec=whirl\nIcon=whirl\nNoDisplay=true\nX-KDE-autostart-phase=2\n"


def starts_at_login(entry: Path = AUTOSTART, system: Path = SYSTEM_AUTOSTART) -> bool:
    # A user entry of the same name overrides the system-wide one.
    return "Hidden=true" not in entry.read_text() if entry.is_file() else system.is_file()


def set_start_at_login(on: bool, entry: Path = AUTOSTART) -> None:
    # Hidden=true, not a deleted file, also turns off a system-wide entry of the same name.
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(ENTRY if on else ENTRY + "Hidden=true\n")


class SettingsPanel(QWidget):
    def __init__(self, settings: QSettings, icon: QIcon, hint: str, open_wheel: Callable[[], None],
                 apply_theme: Callable[[str], None], restart: Callable[[], None], quit_app: Callable[[], None]):
        super().__init__(None, Qt.Window)
        self.settings = settings
        self.setWindowTitle(_("Settings") + " — Whirl")
        self.setWindowIcon(icon)

        title = QLabel("<b>Whirl</b>")
        about = QLabel(hint)
        about.setWordWrap(True)

        self.language = QComboBox()
        self.language.addItem(_("Automatic (desktop language)"), "")
        for code, name in sorted(i18n.NAMES.items(), key=lambda item: item[1].casefold()):
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(settings.value("language", ""))))
        self.restart_note = QLabel(_("Restart Whirl to use the new language."))
        self.restart_note.setWordWrap(True)
        restart_now = QPushButton(_("Restart"))
        restart_now.clicked.connect(restart)
        note = QHBoxLayout()
        note.addWidget(self.restart_note, 1)
        note.addWidget(restart_now)
        self.restart_row = QWidget()
        self.restart_row.setLayout(note)
        self.restart_row.hide()
        self.language.currentIndexChanged.connect(self._language_changed)

        self.theme = QComboBox()
        for key, label in (("system", _("System")), ("light", _("Light")), ("dark", _("Dark"))):
            self.theme.addItem(label, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.value("theme", "system"))))
        self.theme.currentIndexChanged.connect(lambda: apply_theme(self.theme.currentData()))

        self.login = QCheckBox(_("Start at login"))
        self.login.setChecked(starts_at_login())
        self.login.toggled.connect(set_start_at_login)

        form = QFormLayout()
        form.addRow(_("Language"), self.language)
        form.addRow("", self.restart_row)
        form.addRow(_("Theme"), self.theme)
        form.addRow("", self.login)

        wheel = QPushButton(_("Open the wheel"))
        wheel.clicked.connect(lambda: (self.hide(), open_wheel()))
        leave = QPushButton(_("Quit"))
        leave.clicked.connect(quit_app)
        buttons = QHBoxLayout()
        buttons.addWidget(wheel)
        buttons.addStretch(1)
        buttons.addWidget(leave)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(about)
        layout.addSpacing(8)
        layout.addLayout(form)
        layout.addStretch(1)
        layout.addLayout(buttons)
        self.setMinimumWidth(420)

    def _language_changed(self) -> None:
        code = self.language.currentData()
        self.settings.setValue("language", code)
        self.settings.sync()  # i18n reads the file itself at the next start
        target = code or i18n.load(i18n.languages())[0]
        self.restart_row.setVisible(target != i18n.LANGUAGE)

    def toggle(self) -> None:
        if self.isVisible() and self.isActiveWindow():
            self.hide()
            return
        self.login.blockSignals(True)  # only show what the installer may have changed meanwhile
        self.login.setChecked(starts_at_login())
        self.login.blockSignals(False)
        self.show()
        self.raise_()
        self.activateWindow()
