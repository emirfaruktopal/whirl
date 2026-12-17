"""Real KDE desktop tests: they open Dolphin windows, so they only run on request:
WHIRL_DESKTOP_TESTS=1 pytest tests/test_desktop.py"""

import os
import subprocess
import time

import pytest

from whirl import selection

pytestmark = pytest.mark.skipif(os.environ.get("WHIRL_DESKTOP_TESTS") != "1", reason="masaüstü testi istenmedi")


def dolphin(*args):
    before = set(subprocess.run(["pgrep", "dolphin"], capture_output=True, text=True).stdout.split())
    # conftest sets QT_QPA_PLATFORM=offscreen; a Dolphin inheriting it has no Wayland clipboard.
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    subprocess.Popen(["dolphin", "--new-window", *args], env=env, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    for _ in range(50):
        time.sleep(0.1)
        new = set(subprocess.run(["pgrep", "dolphin"], capture_output=True, text=True).stdout.split()) - before
        if new and selection.dolphin_windows(f"org.kde.dolphin-{(pid := int(new.pop()))}"):
            time.sleep(1.5)  # let the view load and select
            return pid
    pytest.fail("Dolphin açılmadı")


def close(pid):
    subprocess.run(["gdbus", "call", "--session", "--dest", f"org.kde.dolphin-{pid}", "--object-path",
                    "/dolphin/Dolphin_1", "--method", "org.kde.KMainWindow.activateAction", "file_close"],
                   capture_output=True)


def test_reads_selection_and_keeps_clipboard(png):
    subprocess.run(["wl-copy"], input=b"onceki pano", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pid = dolphin("--select", str(png))
    try:
        assert selection.dolphin_selection(pid) == [png]
    finally:
        close(pid)
    assert subprocess.run(["wl-paste", "-n"], capture_output=True).stdout == b"onceki pano"


def test_no_selection_returns_nothing(png):
    pid = dolphin(str(png.parent))
    try:
        assert selection.dolphin_selection(pid) == []
    finally:
        close(pid)
