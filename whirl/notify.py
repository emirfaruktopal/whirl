"""Notifications with actions (notify-send) and "show in folder" (FileManager1)."""

from __future__ import annotations

import shutil
import subprocess
import threading
from pathlib import Path
from typing import Callable
from urllib.parse import quote

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def notify(title: str, body: str, icon: str = "whirl", actions: dict[str, str] | None = None,
           on_action: Callable[[str], None] | None = None, critical: bool = False) -> None:
    """on_action runs in a worker thread; hop to the GUI thread before touching Qt."""
    if not shutil.which("notify-send"):
        print(f"[Whirl] {title}: {body}")
        return
    argv = ["notify-send", "--app-name=Whirl", f"--icon={icon}",
            f"--urgency={'critical' if critical else 'normal'}"]
    argv += [f"--action={k}={v}" for k, v in (actions or {}).items()]
    if actions:
        argv.append("--wait")  # blocks until closed and prints the chosen action
    argv += ["--", title, body]

    def run():
        try:
            key = subprocess.run(argv, capture_output=True, text=True).stdout.strip()
        except OSError:
            return
        if key and on_action:
            on_action(key)

    threading.Thread(target=run, daemon=True).start()


def show_in_folder(path: Path) -> None:
    try:
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.FileManager1",
                            "--object-path", "/org/freedesktop/FileManager1",
                            "--method", "org.freedesktop.FileManager1.ShowItems",
                            # quote() leaves no ' that could break out of the GVariant string
                            f"['file://{quote(str(path))}']", "''"], capture_output=True, timeout=5)
        if r.returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def open_file(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
