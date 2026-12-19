"""Copy and move for the Alt wheel. No Qt.

Same promise as conversions: nothing existing is ever overwritten ("a (1).txt"),
and a move removes the source only after the copy is complete.
"""

from __future__ import annotations

import errno
import os
import secrets
import shutil
from pathlib import Path

from whirl.convert import _publish
from whirl.i18n import _


def copy_to(src: Path, folder: Path) -> Path:
    tmp = folder / f".{src.name}.whirl-{secrets.token_hex(4)}.part"
    try:
        shutil.copy2(src, tmp)
        return _publish(tmp, folder, src.stem, src.suffix.lstrip("."))
    finally:
        tmp.unlink(missing_ok=True)


def move_to(src: Path, folder: Path) -> Path:
    if src.parent.resolve() == folder.resolve():
        return src
    try:
        dst = _publish(src, folder, src.stem, src.suffix.lstrip("."))  # a hard link: same disk
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK):
            raise
        dst = copy_to(src, folder)  # another disk: copy first
        if dst.stat().st_size != src.stat().st_size:
            dst.unlink()
            raise OSError(_("{file} was copied incompletely; the original was left in place").format(file=src.name)) from exc
    os.unlink(src)
    return dst
