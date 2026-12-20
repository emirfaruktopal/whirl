"""Entry point: single instance over D-Bus, tray icon, and wiring of the modules."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import (QFile, QLibraryInfo, QLocale, QMimeData, QObject, QPoint, QSettings, Qt, QTimer,
                            QTranslator, Signal)
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtGui import QCursor, QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMenu, QSystemTrayIcon

from whirl import (__version__, compositor, convert, distro, fileops, i18n, kwin, notify, selection, usersetup,
                   wayland, x11keys)
from whirl.i18n import _
from whirl.tools import TOOLS, terminal
from whirl.ui.settings import SettingsPanel

ICON = Path(__file__).with_name("whirl.svg")


def icon() -> QIcon:
    return QIcon.fromTheme("whirl", QIcon(str(ICON)))


def icon_name() -> str:
    return "whirl" if QIcon.hasThemeIcon("whirl") else str(ICON)


def qt_clipboard_files() -> list[Path]:
    data = QGuiApplication.clipboard().mimeData()
    files = [Path(u.toLocalFile()) for u in data.urls() if u.isLocalFile()] if data else []
    return [f for f in files if f.exists()]


class Bridge(QObject):
    """Carries results from worker threads to the GUI thread."""

    selected = Signal(list, int, int, str, str, bool)  # files, x, y, screen, mode, read from the file manager
    failed = Signal(str)
    action = Signal(str, list)  # notification action, ok results
    tap = Signal(object)  # x11keys.Tap


class Whirl(QObject):
    def __init__(self, app: QApplication, service: kwin.Service):
        super().__init__()
        from whirl.ui.jobs import JobQueue, ProgressWindow
        from whirl.ui.overlay import Overlay
        from whirl.ui.shelf import Shelf

        self.app = app
        self.settings = QSettings("whirl", "whirl")
        self.apply_theme(self.settings.value("theme", "system"))
        self.overlay = Overlay()
        self.kde = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
        self.shelf = Shelf()
        self.queue = JobQueue()
        self.progress = ProgressWindow(self.queue)
        self.bridge = Bridge()
        self._reading = False

        self.overlay.chosen.connect(self.convert)
        self.overlay.closed.connect(self.progress.reveal)  # wheel hidden mid-job: show the list
        self.progress.hold = self.overlay.isVisible
        self.queue.progress.connect(self._job_progress)
        self.queue.done.connect(self._job_done)
        self._wheel_jobs: dict[int, float] = {}  # jobs the wheel shows: id -> progress
        self._wheel_pending: set[int] = set()
        self._wheel_ok = False
        self.overlay.blocked.connect(self.blocked)
        self.queue.batch_done.connect(self.report)
        self.bridge.selected.connect(self._selected)
        self.bridge.failed.connect(lambda msg: notify.notify(_("Could not read the selection"), msg, icon="dialog-warning"))
        self.bridge.action.connect(self.on_action)
        service.wheel.connect(self.on_wheel)
        service.open_files.connect(lambda files: self.overlay.show_wheel([Path(f) for f in files]))
        service.files.connect(self.on_files)
        service.settings.connect(lambda: self.panel.toggle())  # the panel exists before any call arrives

        if self.settings.value("setup", "") != __version__:  # first start after an install or an update
            done = usersetup.add()
            self.settings.setValue("setup", __version__)
            if done:
                notify.notify(_("Whirl is set up"), "\n".join(line.strip() for line in done), icon=icon_name())
        self.shift_ready = (self.kde and kwin.load_script()) or compositor.hooked()
        self.x11 = None
        if not self.shift_ready and QGuiApplication.platformName() == "xcb" and x11keys.available():
            self.x11 = x11keys.Listener(self.bridge.tap.emit)
            self.bridge.tap.connect(self.on_x11_tap)
            self.x11.start()
            self.shift_ready = True
        self.overlay.wheel.keys = self.shift_ready
        self.overlay.wheel.own_keys = compositor.gnome() and self.shift_ready
        hint = _("Whirl — tap Shift, Ctrl or Alt in a file manager") if self.shift_ready \
            else _("Whirl — shortcut: whirl --wheel convert")
        self.panel = SettingsPanel(self.settings, icon(), hint, self.open_empty_wheel, self.apply_theme,
                                   self.restart, self.app.quit)
        self.tray = self.make_tray(hint)
        app.aboutToQuit.connect(self.shutdown)
        if not self.shift_ready and not self.settings.value("shortcut_hint_shown", False, bool):
            # Outside Plasma only the desktop's own shortcut settings can start a wheel.
            notify.notify(_("Add a shortcut for Whirl"),
                          _("In your desktop settings, assign this command to a key:\nwhirl --wheel convert\n"
                            "(tools for Tools, actions for Actions). Copy the files first (Ctrl+C) "
                            "or drag them onto the wheel that opens."), icon=icon_name())
            self.settings.setValue("shortcut_hint_shown", True)

    # ---- setup -------------------------------------------------------------

    def apply_theme(self, name: str) -> None:
        scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(name, Qt.ColorScheme.Unknown)
        QGuiApplication.styleHints().setColorScheme(scheme)
        self.settings.setValue("theme", name)

    def make_tray(self, hint: str) -> QSystemTrayIcon | None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return None
        tray = QSystemTrayIcon(icon(), self)
        tray.setToolTip(hint)
        tray.activated.connect(lambda reason: reason == QSystemTrayIcon.Trigger and self.panel.toggle())
        menu = QMenu()
        menu.addAction(_("Settings"), self.panel.toggle)
        menu.addAction(_("Open the wheel"), self.open_empty_wheel)
        menu.addSeparator()
        menu.addAction(_("Quit"), self.app.quit)
        tray.setContextMenu(menu)
        tray.show()
        self._menu = menu
        return tray

    def open_empty_wheel(self) -> None:
        self.on_wheel("convert", "cli", 0, -1, -1, "")

    def restart(self) -> None:
        self.shutdown()
        os.execv(sys.executable, [sys.executable, "-m", "whirl"])  # the D-Bus name goes with the old image

    def shutdown(self) -> None:
        kwin.unload_script()
        self.queue.shutdown()

    # ---- Shift / Ctrl / Alt ------------------------------------------------

    def on_wheel(self, mode: str, window_class: str, pid: int, x: int, y: int, screen: str) -> None:
        if self.overlay.isVisible():
            wheel = self.overlay.wheel
            if wheel.mode == mode or wheel.busy is not None:
                self.overlay.close_wheel()  # the same key again closes the wheel
            else:
                wheel.set_mode(mode)  # another key switches wheels, even mid-drag
            return
        if window_class == "tap":  # a compositor binding (Sway, Hyprland, …): only over file managers
            win = compositor.active_window()
            if not win or not selection.FILE_MANAGERS.search(win.window_class):
                return
            window_class, pid = win.window_class, win.pid
            x, y, screen = (win.x, win.y, "") if win.x is not None else (-1, -1, "")
        if self._reading:
            return
        # A desktop shortcut ("cli") may come from any window: only the files already
        # copied are used. Otherwise the window is a file manager, made to copy its selection.
        direct = window_class != "cli"
        if direct and QGuiApplication.platformName() == "xcb" and x11keys.available():
            return self._x11_copy(mode)
        self._reading = True
        dolphin = "dolphin" in window_class.lower() and pid > 0  # its D-Bus name carries the pid

        def read():
            try:
                if dolphin:
                    files = selection.dolphin_selection(pid)
                elif direct:
                    files = selection.copied_files(wayland.copy)
                else:
                    files = selection.clipboard_files()
                self.bridge.selected.emit(files, x, y, screen, mode, direct)
            except selection.SelectionError as exc:
                self.bridge.failed.emit(str(exc))
            except (OSError, subprocess.SubprocessError) as exc:
                self.bridge.failed.emit(str(exc))
            finally:
                self._reading = False

        threading.Thread(target=read, daemon=True).start()

    def on_files(self, mode: str, files: list, x: int, y: int) -> None:
        if self.overlay.isVisible():
            return self.on_wheel(mode, "whirl", 0, x, y, "")
        self._selected([p for f in files if (p := Path(f)).exists()], x, y, "", mode, True)

    def on_x11_tap(self, tap) -> None:
        if self.overlay.isVisible():
            return self.on_wheel(tap.mode, tap.window_class, 0, -1, -1, "")
        if not (tap.desktop or selection.FILE_MANAGERS.search(tap.window_class)) or self._reading:
            return
        if tap.dragging:  # Ctrl+C now would change the drop; wait for the drag instead
            return self.overlay.show_wheel([], *self._cursor(), tap.mode)
        self._x11_copy(tap.mode)

    def _x11_copy(self, mode: str) -> None:
        # The selection of an X11 file manager cannot be read, but it copies on Ctrl+C:
        # copy, read the files, then give the clipboard back what it held.
        if self._reading:
            return
        self._reading = True
        clip = QGuiApplication.clipboard()
        old = clip.mimeData()
        saved = {f: old.data(f) for f in old.formats()} if old else {}
        changed = False
        done = False
        timer = QTimer(self)
        timer.setSingleShot(True)

        def on_change():
            nonlocal changed
            changed = True
            finish()

        def finish():
            nonlocal done
            if done:
                return
            done = True
            try:
                clip.dataChanged.disconnect(on_change)
            except RuntimeError:
                pass
            timer.stop()
            files = qt_clipboard_files() if changed else []
            if changed:
                back = QMimeData()
                for f, data in saved.items():
                    back.setData(f, data)
                clip.setMimeData(back)
            self._reading = False
            self.overlay.show_wheel(files, *self._cursor(), mode, prompt=True)

        clip.dataChanged.connect(on_change)
        timer.timeout.connect(finish)
        timer.start(800)  # nothing selected: no copy happens
        try:
            x11keys.copy()
        except Exception:
            finish()

    def _cursor(self) -> tuple:
        pos = QCursor.pos()
        scr = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        return pos.x() - scr.geometry().x(), pos.y() - scr.geometry().y(), scr.name()

    def _selected(self, files: list, x: int, y: int, screen: str, mode: str, direct: bool) -> None:
        if x < 0:  # no position from the compositor: X11 knows the cursor, Wayland does not
            x, y, screen = self._cursor() if QGuiApplication.platformName() == "xcb" else (None, None, "")
        elif not screen and (scr := QGuiApplication.screenAt(QPoint(x, y))):  # global (GNOME, Hyprland)
            x, y, screen = x - scr.geometry().x(), y - scr.geometry().y(), scr.name()
        # Nothing selected in the file manager may mean a drag in progress: wait invisibly
        # for a moment. Elsewhere show an empty wheel that files can be dragged onto.
        self.overlay.show_wheel(files, x, y, screen, mode, prompt=not direct)
        if not files and not direct:
            # X11, Wayland without wl-paste, or a compositor that refuses it (GNOME): a
            # focused window may read the clipboard, so look again once the wheel has focus.
            QTimer.singleShot(300, self._late_clipboard)

    def _late_clipboard(self) -> None:
        wheel = self.overlay.wheel
        if self.overlay.isVisible() and not wheel.files and wheel.busy is None:
            files = qt_clipboard_files()
            if files:
                wheel.set_files(files, wheel.mode)
                wheel.update()

    # ---- progress in the wheel ---------------------------------------------

    def convert(self, files: list, fmt: str) -> None:
        if fmt.startswith("act:"):
            return self.act(fmt, [Path(f) for f in files])
        self._wheel_jobs = dict.fromkeys(self.queue.submit(files, fmt), 0.0)
        self._wheel_pending = set(self._wheel_jobs)
        self._wheel_ok = False

    def _job_progress(self, job: int, frac: float) -> None:
        if job in self._wheel_jobs:
            self._wheel_jobs[job] = frac
            self.overlay.wheel.set_progress(sum(self._wheel_jobs.values()) / len(self._wheel_jobs))

    def _job_done(self, job: int, result) -> None:
        if job not in self._wheel_pending:
            return
        self._job_progress(job, 1.0)
        self._wheel_ok |= result.status == "ok"
        self._wheel_pending.discard(job)
        if not self._wheel_pending:
            self._wheel_jobs = {}
            self.overlay.finish(self._wheel_ok)

    # ---- Alt wheel: actions -------------------------------------------------

    def act(self, action: str, files: list[Path]) -> None:
        if action == "act:shelf":
            self.shelf.add(files)
        elif action == "act:path":
            text = "\n".join(map(str, files))
            if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
                selection._wl_copy("--type", "text/plain;charset=utf-8", data=text.encode())
            else:  # X11, or Wayland without wl-clipboard: Qt owns it while Whirl runs
                QGuiApplication.clipboard().setText(text)
            notify.notify(_("Path copied"), "\n".join(map(str, files[:4])), icon=icon_name())
        elif action == "act:terminal":
            folder = files[0].parent
            if (cmd := terminal(folder)):
                subprocess.Popen(cmd, cwd=folder, start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif action == "act:send":
            self.send(files)
        elif action in ("act:copy", "act:move"):
            move = action == "act:move"
            folder = QFileDialog.getExistingDirectory(None, _("Move to") if move else _("Copy to"),
                                                      str(files[0].parent))
            if folder:
                threading.Thread(target=self._copy, args=(files, Path(folder), move), daemon=True).start()

    def _copy(self, files: list[Path], folder: Path, move: bool) -> None:
        done, errors = [], []
        for f in files:
            try:
                out = (fileops.move_to if move else fileops.copy_to)(f, folder)
                done.append(convert.Result(f, "", "ok", out))
            except OSError as exc:
                errors.append(f"{f.name}: {exc.strerror or exc}")
        title = _("Files moved") if move else _("Files copied")
        body = _("Files: {count} → {folder}").format(count=len(done), folder=folder)
        body += "".join(f"\n{e}" for e in errors[:4])
        notify.notify(title if done else _("Could not do it"), body,
                      icon=icon_name() if done else "dialog-error",
                      actions={"show": _("Show in folder")} if done else {},
                      on_action=lambda key: self.bridge.action.emit(key, done))

    def send(self, files: list[Path]) -> None:
        try:
            out = subprocess.run(["kdeconnect-cli", "-a", "--id-name-only"], capture_output=True, text=True,
                                 timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            out = ""
        devices = dict(line.split(" ", 1) for line in out.splitlines() if " " in line)
        if not devices:
            notify.notify(_("No connected device"), _("No device paired with KDE Connect is reachable."),
                          icon="dialog-warning")
            return
        name = next(iter(devices.values()))
        if len(devices) > 1:
            name, ok = QInputDialog.getItem(None, "Whirl", _("Send to which device?"), list(devices.values()), 0, False)
            if not ok:
                return
        device = next(i for i, n in devices.items() if n == name)

        def share():
            failed = []
            for f in files:
                try:
                    if subprocess.run(["kdeconnect-cli", "-d", device, "--share", str(f)],
                                      capture_output=True, timeout=60).returncode:
                        failed.append(f.name)
                except (OSError, subprocess.TimeoutExpired):
                    failed.append(f.name)
            notify.notify(_("Sent") if not failed else _("Could not send"),
                          _("Files: {count} → {device}").format(count=len(files) - len(failed), device=name)
                          + "".join(f"\n{n}" for n in failed[:4]),
                          icon=icon_name() if not failed else "dialog-error")

        threading.Thread(target=share, daemon=True).start()

    # ---- results -----------------------------------------------------------

    def blocked(self, fmt: str, package: str) -> None:
        what = TOOLS[fmt].label if fmt in TOOLS else fmt.upper() if ":" not in fmt else _("This action")
        notify.notify(_("{action}: a tool is missing").format(action=what),
                      _("'{packages}' is needed.\nTo install: {command}").format(
                          packages=distro.packages(package), command=distro.install_hint(package)),
                      icon="dialog-warning")

    def report(self, results: list) -> None:
        by = {s: [r for r in results if r.status == s] for s in ("ok", "failed", "skipped", "cancelled")}
        ok = by["ok"]
        tool = results[0].fmt in TOOLS
        if len(results) == 1 and ok:
            title = TOOLS[ok[0].fmt].label if tool else _("Converted")
            body = _("{file} created").format(file=ok[0].output.name)
        else:
            words = {"ok": _("Done: {count}") if tool else _("Converted: {count}"), "failed": _("Failed: {count}"),
                     "skipped": _("Skipped: {count}"), "cancelled": _("Cancelled: {count}")}
            body = ", ".join(words[k].format(count=len(v)) for k, v in by.items() if v)
            title = (_("Done") if ok else _("Could not do it")) if tool else \
                (_("Conversion done") if ok else _("Conversion failed"))
        for r in (by["failed"] + by["skipped"])[:4]:
            body += f"\n{r.src.name}: {r.message}"
        actions = {}
        if len(ok) == 1:
            actions["open"] = _("Open")
        if ok:
            actions |= {"show": _("Show in folder"), "undo": _("Undo")}
        notify.notify(title, body, icon=icon_name() if ok else "dialog-error", actions=actions,
                      on_action=lambda key: self.bridge.action.emit(key, ok), critical=bool(by["failed"]) and not ok)

    def on_action(self, key: str, ok: list) -> None:
        if key == "open":
            notify.open_file(ok[0].output)
        elif key == "show":
            notify.show_in_folder(ok[0].output)
        elif key == "undo":
            kept = sum(not (convert.can_undo(r) and QFile.moveToTrash(str(r.output))) for r in ok)
            notify.notify(_("Undone") if not kept else _("Partly undone"),
                          _("The created files were moved to the trash.") if not kept
                          else _("Files kept because they changed since: {count}").format(count=kept),
                          icon=icon_name())


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="whirl", description=_("Whirl: select or copy files, then pick from the wheel"))
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--open", nargs="*", metavar=_("FILE"), help=_("open the wheel for these files in the middle of the screen"))
    p.add_argument("--wheel", choices=["convert", "tools", "actions"],
                   help=_("open the wheel with the copied files on the clipboard; for desktop shortcuts"))
    p.add_argument("--remove-setup", action="store_true",
                   help=_("remove the shortcuts and desktop settings Whirl added; run it before removing the package"))
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    if args.remove_setup:
        usersetup.remove()
        QSettings("whirl", "whirl").remove("setup")  # set up again if Whirl is installed again
        return 0
    files = [str(Path(f).resolve()) for f in args.open or []]

    QApplication.setDesktopFileName("whirl")  # Wayland app_id; the KWin script matches on it
    app = QApplication(sys.argv[:1])
    app.setApplicationName("whirl")
    app.setApplicationDisplayName("Whirl")
    app.setWindowIcon(icon())
    app.setQuitOnLastWindowClosed(False)
    qt_texts = QTranslator(app)  # the buttons of Qt's own dialogs, in Whirl's language
    if qt_texts.load(QLocale(i18n.LANGUAGE), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_texts)

    service = kwin.Service()
    if not service.register():
        # Already running: hand the request over the session bus.
        def call(method: str, *values) -> None:
            msg = QDBusMessage.createMethodCall(kwin.SERVICE, kwin.PATH, kwin.INTERFACE, method)
            msg.setArguments(list(values))
            QDBusConnection.sessionBus().call(msg)

        if files:
            call("Open", files)
        elif args.wheel:
            call("Wheel", args.wheel, "cli", 0, -1, -1, "")
        elif args.open is not None:  # the menu entry: show the settings, also where there is no tray
            call("Settings")
        else:
            print(_("Whirl is already running."), file=sys.stderr)
        return 0
    whirl = Whirl(app, service)
    if files:
        whirl.overlay.show_wheel([Path(f) for f in files])
    elif args.wheel:
        whirl.on_wheel(args.wheel, "cli", 0, -1, -1, "")
    elif args.open is not None:
        whirl.panel.toggle()
    return app.exec()
