import os
import shutil
import subprocess
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _make(cmd, path):
    subprocess.run(cmd, check=True)
    return path


@pytest.fixture
def png(tmp_path) -> Path:
    if not shutil.which("magick"):
        pytest.skip("ImageMagick yok")
    p = tmp_path / "foto.png"
    return _make(["magick", "-size", "64x48", "gradient:teal-white", str(p)], p)


@pytest.fixture
def video(tmp_path) -> Path:
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg yok")
    p = tmp_path / "klip.mp4"
    return _make(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=d=8:s=320x240",
                  "-f", "lavfi", "-i", "sine=d=8", "-shortest", str(p)], p)


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])
