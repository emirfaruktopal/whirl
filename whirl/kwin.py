"""KDE Plasma integration: load the KWin script and receive its D-Bus calls."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtDBus import QDBusConnection

SERVICE = "org.whirl.Whirl"
PATH = "/Whirl"
INTERFACE = "org.whirl.Whirl"
SCRIPT = Path(__file__).with_name("kwin") / "whirl.js"
PLUGIN = "whirl"


def _kwin(method: str, *args: str) -> str | None:
    if not shutil.which("gdbus"):
        return None
    try:
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/Scripting",
                            "--method", f"org.kde.kwin.Scripting.{method}", *args],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def load_script() -> bool:
    if _kwin("isScriptLoaded", PLUGIN) == "(true,)":
        _kwin("unloadScript", PLUGIN)  # left over from a crash, maybe from another path
    loaded = _kwin("loadScript", str(SCRIPT), PLUGIN)
    if loaded is None or loaded.startswith("(-1"):
        return False
    _kwin("start")
    return True


def unload_script() -> None:
    _kwin("unloadScript", PLUGIN)


class Service(QObject):
    """D-Bus object the KWin script and `whirl --open` talk to."""

    wheel = Signal(str, str, int, int, int, str)  # mode, window class, pid, x, y on screen, screen name
    open_files = Signal(list)
    settings = Signal()
    files = Signal(str, list, int, int)  # mode, selected files, x, y in global coordinates

    def register(self) -> bool:
        bus = QDBusConnection.sessionBus()
        if not bus.registerService(SERVICE):
            return False  # another Whirl owns the name
        return bus.registerObject(PATH, INTERFACE, self, QDBusConnection.ExportAllSlots)

    @Slot(str, str, int, int, int, str)
    def Wheel(self, mode, window_class, pid, x, y, screen):  # noqa: N802 (D-Bus method name)
        if mode in ("convert", "tools", "actions"):
            self.wheel.emit(mode, window_class, pid, x, y, screen)

    @Slot("QStringList")
    def Open(self, files):  # noqa: N802
        self.open_files.emit(list(files))

    @Slot()
    def Settings(self):  # noqa: N802 (Whirl started from the menu while it runs)
        self.settings.emit()

    @Slot(str, "QStringList", int, int)
    def Files(self, mode, files, x, y):  # noqa: N802 (GNOME: the extension reads the selection)
        if mode in ("convert", "tools", "actions"):
            self.files.emit(mode, list(files), x, y)
