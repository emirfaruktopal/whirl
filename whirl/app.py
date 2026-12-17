"""Entry point: single instance over D-Bus, tray icon, and wiring of the modules."""

from __future__ import annotations

import argparse
import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QFile, QObject, QSettings, Qt, Signal
from PySide6.QtGui import QActionGroup, QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMenu, QSystemTrayIcon

from whirl import __version__, convert, fileops, kwin, notify, selection
from whirl.tools import TOOLS

ICON = Path(__file__).with_name("whirl.svg")


def icon() -> QIcon:
    return QIcon.fromTheme("whirl", QIcon(str(ICON)))


def icon_name() -> str:
    return "whirl" if QIcon.hasThemeIcon("whirl") else str(ICON)


class Bridge(QObject):
    """Carries results from worker threads to the GUI thread."""

    selected = Signal(list, int, int, str, str)  # files, x, y, screen, mode
    failed = Signal(str)
    action = Signal(str, list)  # notification action, ok results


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
        self.bridge.failed.connect(lambda msg: notify.notify("Seçim okunamadı", msg, icon="dialog-warning"))
        self.bridge.action.connect(self.on_action)
        service.wheel.connect(self.on_wheel)
        service.open_files.connect(lambda files: self.overlay.show_wheel([Path(f) for f in files]))

        self.shift_ready = kwin.load_script()
        self.tray = self.make_tray()
        app.aboutToQuit.connect(self.shutdown)
        if not self.shift_ready:
            notify.notify("Whirl: Shift kısayolu etkin değil",
                          "KWin betiği yüklenemedi. Shift ile çark yalnızca KDE Plasma'da çalışır.",
                          icon="dialog-warning")

    # ---- setup -------------------------------------------------------------

    def apply_theme(self, name: str) -> None:
        scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(name, Qt.ColorScheme.Unknown)
        QGuiApplication.styleHints().setColorScheme(scheme)
        self.settings.setValue("theme", name)

    def make_tray(self) -> QSystemTrayIcon | None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return None
        tray = QSystemTrayIcon(icon(), self)
        tray.setToolTip("Whirl — Dolphin'de dosya seçip Shift, Ctrl ya da Alt'a dokunun" if self.shift_ready
                        else "Whirl — Shift kısayolu etkin değil")
        menu = QMenu()
        theme = menu.addMenu("Tema")
        group = QActionGroup(theme)
        current = self.settings.value("theme", "system")
        for key, label in (("system", "Sistem"), ("light", "Açık"), ("dark", "Koyu")):
            act = theme.addAction(label)
            act.setCheckable(True)
            act.setChecked(key == current)
            act.triggered.connect(lambda _=False, k=key: self.apply_theme(k))
            group.addAction(act)
        menu.addSeparator()
        menu.addAction("Çık", self.app.quit)
        tray.setContextMenu(menu)
        tray.show()
        self._menu = menu
        return tray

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
        if "dolphin" not in window_class.lower() or self._reading:
            return
        self._reading = True

        def read():
            try:
                files = selection.dolphin_selection(pid)
                self.bridge.selected.emit(files, x, y, screen, mode)
            except selection.SelectionError as exc:
                self.bridge.failed.emit(str(exc))
            except (OSError, subprocess.SubprocessError) as exc:
                self.bridge.failed.emit(str(exc))
            finally:
                self._reading = False

        threading.Thread(target=read, daemon=True).start()

    def _selected(self, files: list, x: int, y: int, screen: str, mode: str) -> None:
        # No selection may still mean a drag in progress: open as an invisible drop
        # target that closes itself if no drag enters it.
        self.overlay.show_wheel(files, x, y, screen, mode)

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
            selection._wl_copy("--type", "text/plain;charset=utf-8", data="\n".join(map(str, files)).encode())
            notify.notify("Yol kopyalandı", "\n".join(map(str, files[:4])), icon=icon_name())
        elif action == "act:terminal":
            subprocess.Popen(["konsole", "--workdir", str(files[0].parent)], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif action == "act:send":
            self.send(files)
        elif action in ("act:copy", "act:move"):
            move = action == "act:move"
            folder = QFileDialog.getExistingDirectory(None, "Nereye taşınsın?" if move else "Nereye kopyalansın?",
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
        verb = "taşındı" if move else "kopyalandı"
        body = f"{len(done)} dosya {verb} → {folder}" + "".join(f"\n{e}" for e in errors[:4])
        notify.notify(f"Dosyalar {verb}" if done else "Yapılamadı", body,
                      icon=icon_name() if done else "dialog-error", actions={"show": "Klasörde göster"} if done else {},
                      on_action=lambda key: self.bridge.action.emit(key, done))

    def send(self, files: list[Path]) -> None:
        try:
            out = subprocess.run(["kdeconnect-cli", "-a", "--id-name-only"], capture_output=True, text=True,
                                 timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            out = ""
        devices = dict(line.split(" ", 1) for line in out.splitlines() if " " in line)
        if not devices:
            notify.notify("Bağlı cihaz yok", "KDE Connect ile eşleşmiş ve erişilebilir bir cihaz bulunamadı.",
                          icon="dialog-warning")
            return
        name = next(iter(devices.values()))
        if len(devices) > 1:
            name, ok = QInputDialog.getItem(None, "Whirl", "Hangi cihaza gönderilsin?", list(devices.values()), 0, False)
            if not ok:
                return
        device = next(i for i, n in devices.items() if n == name)

        def share():
            failed = [f.name for f in files if subprocess.run(
                ["kdeconnect-cli", "-d", device, "--share", str(f)], capture_output=True, timeout=60).returncode]
            notify.notify("Gönderildi" if not failed else "Gönderilemedi",
                          f"{len(files) - len(failed)} dosya → {name}" + "".join(f"\n{n}" for n in failed[:4]),
                          icon=icon_name() if not failed else "dialog-error")

        threading.Thread(target=share, daemon=True).start()

    # ---- results -----------------------------------------------------------

    def blocked(self, fmt: str, package: str) -> None:
        what = TOOLS[fmt].label if fmt in TOOLS else fmt.upper() if ":" not in fmt else "Bu işlem"
        notify.notify(f"{what}: araç eksik",
                      f"'{package}' gerekli.\nKurmak için: sudo pacman -S {package}",
                      icon="dialog-warning")

    def report(self, results: list) -> None:
        by = {s: [r for r in results if r.status == s] for s in ("ok", "failed", "skipped", "cancelled")}
        ok = by["ok"]
        tool = results[0].fmt in TOOLS
        if len(results) == 1 and ok:
            title, body = TOOLS[ok[0].fmt].label if tool else "Dönüştürüldü", f"{ok[0].output.name} oluşturuldu"
        else:
            words = {"ok": "tamamlandı" if tool else "dönüştürüldü", "failed": "hata", "skipped": "atlandı",
                     "cancelled": "iptal"}
            body = ", ".join(f"{len(v)} {words[k]}" for k, v in by.items() if v)
            title = ("Tamamlandı" if ok else "Yapılamadı") if tool else \
                ("Dönüştürme tamamlandı" if ok else "Dönüştürme yapılamadı")
        for r in (by["failed"] + by["skipped"])[:4]:
            body += f"\n{r.src.name}: {r.message}"
        actions = {}
        if len(ok) == 1:
            actions["open"] = "Aç"
        if ok:
            actions |= {"show": "Klasörde göster", "undo": "Geri al"}
        notify.notify(title, body, icon=icon_name() if ok else "dialog-error", actions=actions,
                      on_action=lambda key: self.bridge.action.emit(key, ok), critical=bool(by["failed"]) and not ok)

    def on_action(self, key: str, ok: list) -> None:
        if key == "open":
            notify.open_file(ok[0].output)
        elif key == "show":
            notify.show_in_folder(ok[0].output)
        elif key == "undo":
            kept = sum(not (convert.can_undo(r) and QFile.moveToTrash(str(r.output))) for r in ok)
            notify.notify("Geri alındı" if not kept else "Kısmen geri alındı",
                          "Oluşturulan dosyalar çöpe taşındı." if not kept
                          else f"{kept} dosya sonradan değiştiği için bırakıldı.", icon=icon_name())


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="whirl", description="Whirl: Dolphin'de dosya seç, Shift'e dokun, çarktan formatı seç")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--open", nargs="+", metavar="DOSYA", help="çarkı bu dosyalar için ekranın ortasında aç")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    files = [str(Path(f).resolve()) for f in args.open or []]

    QApplication.setDesktopFileName("whirl")  # Wayland app_id; the KWin script matches on it
    app = QApplication(sys.argv[:1])
    app.setApplicationName("whirl")
    app.setApplicationDisplayName("Whirl")
    app.setWindowIcon(icon())
    app.setQuitOnLastWindowClosed(False)

    service = kwin.Service()
    if not service.register():
        if files:  # hand the files to the running instance
            subprocess.run(["gdbus", "call", "--session", "--dest", kwin.SERVICE, "--object-path", kwin.PATH,
                            "--method", f"{kwin.INTERFACE}.Open", str(files)], capture_output=True)
        else:
            print("Whirl zaten çalışıyor.", file=sys.stderr)
        return 0
    whirl = Whirl(app, service)
    if files:
        whirl.overlay.show_wheel([Path(f) for f in files])
    return app.exec()
