import os
import shutil
import subprocess
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["LANGUAGE"] = "en"  # the tests check the English texts, whatever the desktop language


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


@pytest.fixture
def pdf(tmp_path) -> Path:
    """Two pages with real text, so pdftotext has something to read."""
    if not shutil.which("magick") or not shutil.which("gs"):
        pytest.skip("ImageMagick/Ghostscript yok")
    p = tmp_path / "rapor.pdf"
    ps = tmp_path / "r.ps"
    ps.write_text("%!PS\n/Helvetica findfont 24 scalefont setfont\n"
                  "72 700 moveto (Birinci sayfa) show showpage\n72 700 moveto (Ikinci sayfa) show showpage\n")
    return _make(["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", f"-sOutputFile={p}", str(ps)], p)
