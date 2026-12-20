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

from whirl import formats
from whirl.convert import _publish
from whirl.i18n import _


def _split_name(src: Path) -> tuple[str, str]:
    if src.name.lower().endswith(".tar.gz"):
        return formats.out_name(src), "tar.gz"
    return src.stem, src.suffix.lstrip(".")


def copy_to(src: Path, folder: Path) -> Path:
    tmp = folder / f".{src.name}.whirl-{secrets.token_hex(4)}.part"
    try:
        shutil.copyfile(src, tmp)
        try:
            shutil.copystat(src, tmp)
        except OSError:
            pass
        stem, ext = _split_name(src)
        return _publish(tmp, folder, stem, ext)
    finally:
        tmp.unlink(missing_ok=True)


def move_to(src: Path, folder: Path) -> Path:
    if src.parent.resolve() == folder.resolve():
        return src
    stem, ext = _split_name(src)
    try:
        dst = _publish(src, folder, stem, ext, allow_copy=False)  # a hard link: same disk
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK, errno.EOPNOTSUPP, errno.ENOSYS, errno.EINVAL):
            raise
        before = src.stat()
        dst = copy_to(src, folder)  # another disk: copy first
        after = src.stat()
        if (dst.stat().st_size != before.st_size
                or (after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns)
                != (before.st_ino, before.st_dev, before.st_size, before.st_mtime_ns)):
            dst.unlink()
            raise OSError(_("{file} was copied incompletely; the original was left in place").format(file=src.name)) from exc
    os.unlink(src)
    return dst
