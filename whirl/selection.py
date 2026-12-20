"""Read the files selected in a file manager.

Wayland gives no app access to another app's selection. So Whirl makes the file manager
copy them (Dolphin runs "Copy" over D-Bus, any other gets Ctrl+C from whirl.wayland) and
reads the file URLs from the clipboard (wl-clipboard). The user's clipboard is saved
first and put back afterwards.
"""

from __future__ import annotations

import os
import re
import select
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlparse

from whirl.i18n import _

URI_LIST = "text/uri-list"
COPY_TIMEOUT = 0.6  # seconds to wait for the file manager to fill the clipboard


class SelectionError(Exception):
    pass


def _run(argv: list[str], input: bytes | None = None, timeout: float = 3) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=input, capture_output=True, timeout=timeout)


def _gdbus(dest: str, path: str, method: str, *args: str) -> str | None:
    try:
        r = _run(["gdbus", "call", "--session", "--dest", dest, "--object-path", path, "--method", method, *args])
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode().strip() if r.returncode == 0 else None


def parse_uri_list(data: bytes) -> list[Path]:
    """Local paths from a text/uri-list payload (RFC 2483; '#' lines are comments)."""
    out = []
    for line in data.decode(errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        url = urlparse(line)
        if url.scheme == "file" and url.netloc in ("", "localhost"):
            out.append(Path(unquote(url.path)))
    return out


# ---- clipboard -------------------------------------------------------------

# Window classes the lone-key taps react to; whirl/kwin and whirl/gnome keep a copy.
FILE_MANAGERS = re.compile(r"dolphin|nautilus|thunar|nemo|caja|pcmanfm|krusader|doublecmd|spacefm|peony"
                           r"|elementary\.files|dde-file-manager|konqueror|xfdesktop|whirl", re.I)
# Every file manager puts copied files on the clipboard in one of these forms.
FILE_TYPES = (URI_LIST, "x-special/gnome-copied-files", "x-special/KDE-copied-files")


def clipboard_files() -> list[Path]:
    """Existing files copied (Ctrl+C) in any file manager, read without focus through
    wl-paste. Elsewhere the caller reads Qt's clipboard once the wheel has focus."""
    data = None
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        types = clipboard_types()
        mime = next((t for t in FILE_TYPES if t in types), None)
        data = _paste(mime) if mime else None
    # gnome-copied-files starts with "copy" or "cut"; parse_uri_list skips that line.
    return [f for f in parse_uri_list(data or b"") if f.exists()]


def _paste(mime: str) -> bytes | None:
    r = _run(["wl-paste", "--no-newline", "--type", mime])
    return r.stdout if r.returncode == 0 else None

@dataclass
class Saved:
    mime: str | None  # None: the clipboard was empty
    data: bytes = b""


def clipboard_types() -> list[str]:
    r = _run(["wl-paste", "--list-types"])
    return r.stdout.decode().split() if r.returncode == 0 else []


def save_clipboard() -> Saved:
    types = clipboard_types()
    # The first offered type is the owner's main one; KDE bookkeeping types are not content.
    mime = next((t for t in types if not t.startswith(("application/x-kde", "SAVE_TARGETS"))), None)
    if mime is None:
        return Saved(None)
    r = _run(["wl-paste", "--no-newline", "--type", mime])
    return Saved(mime, r.stdout) if r.returncode == 0 else Saved(None)


def _wl_copy(*args: str, data: bytes = b"") -> None:
    # wl-copy forks a server that keeps the data until something else is copied; it
    # inherits our pipes, so capture nothing or we would wait for it forever.
    subprocess.run(["wl-copy", *args], input=data, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=3)


def restore_clipboard(saved: Saved) -> None:
    if saved.mime is None:
        _wl_copy("--clear")
    else:
        _wl_copy("--type", saved.mime, data=saved.data)


# ---- Dolphin ---------------------------------------------------------------

def dolphin_windows(service: str) -> list[str]:
    xml = _gdbus(service, "/dolphin", "org.freedesktop.DBus.Introspectable.Introspect") or ""
    return [f"/dolphin/{n}" for n in re.findall(r"<node name=\\?\"(Dolphin_\d+)\\?\"", xml)]


def active_dolphin_window(pid: int) -> tuple[str, str]:
    service = f"org.kde.dolphin-{pid}"
    windows = dolphin_windows(service)
    if not windows:
        raise SelectionError(_("Could not reach Dolphin over D-Bus"))
    for path in windows:
        if _gdbus(service, path, "org.kde.dolphin.MainWindow.isActiveWindow") == "(true,)":
            return service, path
    return service, windows[0]


def dolphin_selection(pid: int) -> list[Path]:
    """Files selected in the active window of Dolphin process `pid`; [] when nothing is."""
    if not shutil.which("gdbus"):
        raise SelectionError(_("'{tool}' is needed ({package} package)").format(tool="gdbus", package="glib2"))
    service, path = active_dolphin_window(pid)

    def copy() -> None:
        if _gdbus(service, path, "org.kde.KMainWindow.activateAction", "edit_copy") is None:
            raise SelectionError(_("Could not run Dolphin's Copy action"))

    return copied_files(copy)


def copied_files(copy: Callable[[], object]) -> list[Path]:
    """Files the focused file manager puts on the clipboard when `copy` makes it copy."""
    for tool in ("wl-paste", "wl-copy"):
        if not shutil.which(tool):
            raise SelectionError(_("'{tool}' is needed ({package} package)").format(tool=tool, package="wl-clipboard"))
    saved = save_clipboard()
    # KWin accepts a client's clipboard write only if its input serial is newer than the
    # last clipboard change (kwin src/wayland/seat.cpp, updateSelection). So the clipboard
    # must not be touched before the file manager copies: the key press gave it a fresh
    # serial, writing anything now would make Dolphin's copy look stale and be dropped.
    # Instead watch for the change; with nothing selected "Copy" does nothing, so no
    # change means no selection (an old file list on the clipboard is not mistaken for it).
    watcher = subprocess.Popen(["wl-paste", "--watch", "echo", "changed"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
    changed = False
    try:
        _lines(watcher, 0.15)  # the watcher reports the current clipboard once on start
        if copy() is False:
            raise SelectionError(_("This desktop does not let Whirl press Ctrl+C"))
        changed = _lines(watcher, COPY_TIMEOUT, first_only=True) > 0
        mime = next((t for t in FILE_TYPES if t in clipboard_types()), None) if changed else None
        # gnome-copied-files starts with "copy" or "cut"; parse_uri_list skips that line.
        return [p for p in parse_uri_list(_paste(mime) or b"") if p.is_file()] if mime else []
    finally:
        watcher.kill()
        watcher.wait()
        if changed:
            restore_clipboard(saved)


def _lines(proc: subprocess.Popen, timeout: float, first_only: bool = False) -> int:
    """Count lines `proc` prints within `timeout` seconds."""
    n, deadline = 0, time.monotonic() + timeout
    while (left := deadline - time.monotonic()) > 0:
        if not select.select([proc.stdout], [], [], left)[0] or not proc.stdout.readline():
            break
        n += 1
        if first_only:
            break
    return n
