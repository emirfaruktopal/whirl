"""Run one conversion safely. No Qt.

- The source is only read.
- The engine writes a hidden temp file next to the output.
- The temp file's magic bytes must match the requested format.
- os.link publishes it: the kernel refuses an existing name, so nothing is ever
  overwritten; "photo (1).webp" is used instead.
- On failure or cancel the temp file is removed and nothing is published.
"""

from __future__ import annotations

import os
import secrets
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from whirl import formats
from whirl.engines import Engine
from whirl.registry import engine_for


@dataclass
class Result:
    src: Path
    fmt: str
    status: str  # ok | skipped | failed | cancelled
    output: Path | None = None
    message: str = ""
    stamp: tuple[int, int] | None = None  # (size, mtime_ns) of the output when created


def _publish(tmp: Path, folder: Path, stem: str, ext: str) -> Path:
    for n in range(10000):
        dst = folder / (f"{stem}.{ext}" if n == 0 else f"{stem} ({n}).{ext}")
        try:
            os.link(tmp, dst)
            return dst
        except FileExistsError:
            continue
    raise OSError("Boş bir dosya adı bulunamadı")


def _kill(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)  # the tool may have children (gs under magick)
    except ProcessLookupError:
        pass
    proc.wait()


def convert(src: Path, dst_fmt: str, cancel: threading.Event | None = None,
            on_progress: Callable[[float], None] | None = None,
            engine: Engine | None = None) -> Result:
    src, cancel = Path(src), cancel or threading.Event()
    fail = lambda msg: Result(src, dst_fmt, "failed", message=msg)  # noqa: E731
    if not src.is_file():
        return fail("Dosya bulunamadı")
    if not os.access(src, os.R_OK):
        return fail("Dosya okunamıyor (izin yok)")
    fmt = formats.detect(src)
    if fmt is None:
        return fail("Dosya türü tanınmadı")
    if fmt.id == dst_fmt:
        return Result(src, dst_fmt, "skipped", message=f"Zaten {fmt.label}")
    engine = engine or engine_for(fmt.id, dst_fmt)
    if engine is None:
        return fail(f"{fmt.label} → {dst_fmt.upper()} için kurulu araç yok")
    folder = src.parent
    if not os.access(folder, os.W_OK):
        return fail(f"Klasöre yazılamıyor: {folder}")

    tmp = folder / f".{src.stem}.whirl-{secrets.token_hex(4)}.part.{dst_fmt}"
    duration = engine.duration(src) if on_progress else None
    errlog = tempfile.TemporaryFile()
    try:
        proc = subprocess.Popen(engine.command(src, tmp, fmt.id, dst_fmt), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=errlog, text=True,
                                start_new_session=True)
    except OSError as exc:
        errlog.close()
        return fail(f"{engine.name} başlatılamadı: {exc}")

    def read_progress():
        for line in proc.stdout:
            if duration and (frac := engine.progress(line.strip(), duration)) is not None:
                on_progress(frac)

    reader = threading.Thread(target=read_progress, daemon=True)
    reader.start()
    try:
        while proc.poll() is None:
            if cancel.wait(0.05):
                _kill(proc)
                return Result(src, dst_fmt, "cancelled", message="İptal edildi")
        reader.join(1)
        if proc.returncode != 0:
            errlog.seek(0)
            lines = errlog.read().decode(errors="replace").strip().splitlines()
            return fail(f"{engine.name}: {lines[-1] if lines else f'çıkış kodu {proc.returncode}'}")
        if not tmp.is_file() or tmp.stat().st_size == 0:
            return fail(f"{engine.name} çıktı üretmedi")
        got = formats.sniff(tmp)
        if got != dst_fmt:
            return fail(f"Çıktı doğrulanamadı: {dst_fmt.upper()} beklendi, {got or 'bilinmeyen'} oluştu")
        out = _publish(tmp, folder, src.stem, dst_fmt)
        st = out.stat()
        if on_progress:
            on_progress(1.0)
        return Result(src, dst_fmt, "ok", out, stamp=(st.st_size, st.st_mtime_ns))
    except OSError as exc:
        return fail(str(exc))
    finally:
        if proc.poll() is None:
            _kill(proc)
        errlog.close()
        tmp.unlink(missing_ok=True)


def can_undo(r: Result) -> bool:
    """Undo only touches an output that is unchanged since Whirl created it."""
    if r.status != "ok" or not r.output or not r.stamp:
        return False
    try:
        st = r.output.stat()
    except OSError:
        return False
    return (st.st_size, st.st_mtime_ns) == r.stamp
