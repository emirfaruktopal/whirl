"""Run one conversion safely. No Qt.

- The source is only read.
- The engine writes a hidden temp file next to the output.
- The temp file's magic bytes must match the requested format.
- os.link publishes it: the kernel refuses an existing name, so nothing is ever
  overwritten; "photo (1).webp" is used instead.
- On failure or cancel the temp file is removed and nothing is published.
- An output of many files (every PDF page) is built in a hidden temp folder and
  published as a new folder; a single page is published as a plain file.
- Tools (whirl/tools.py) take the same path with a suffixed name.
"""

from __future__ import annotations

import errno
import os
import secrets
import shutil
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from whirl import formats
from whirl.engines import Engine
from whirl.i18n import _
from whirl.registry import engine_for


@dataclass
class Result:
    src: Path
    fmt: str
    status: str  # ok | skipped | failed | cancelled
    output: Path | None = None
    message: str = ""
    stamp: tuple[int, int] | None = None  # (size, mtime_ns) of the output when created


def _publish_file(src: Path, dst: Path, allow_copy: bool = True) -> None:
    try:
        os.link(src, dst)
        return
    except OSError as exc:
        if (not allow_copy
                or exc.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS, errno.EXDEV, errno.EINVAL)):
            raise
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        wf = os.fdopen(fd, "wb")
    except BaseException:
        os.close(fd)
        dst.unlink(missing_ok=True)
        raise
    try:
        with wf, open(src, "rb") as rf:
            shutil.copyfileobj(rf, wf)
    except BaseException:
        dst.unlink(missing_ok=True)
        raise
    try:
        shutil.copystat(src, dst)
    except OSError:
        pass


def _publish(tmp: Path, folder: Path, stem: str, ext: str, allow_copy: bool = True) -> Path:
    for n in range(10000):
        name = stem if n == 0 else f"{stem} ({n})"
        dst = folder / (f"{name}.{ext}" if ext else name)
        try:
            if tmp.is_dir():
                dst.mkdir()  # exclusive: never reuses an existing folder
                try:
                    for f in sorted(tmp.iterdir()):
                        _publish_file(f, dst / f.name, allow_copy=allow_copy)
                except BaseException:
                    shutil.rmtree(dst, ignore_errors=True)
                    raise
            else:
                _publish_file(tmp, dst, allow_copy=allow_copy)
            return dst
        except FileExistsError:
            continue
    raise OSError(_("No free file name found"))


def _kill(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)  # the tool may have children (gs under magick)
    except ProcessLookupError:
        pass
    proc.wait()


def convert(src: Path | list[Path], dst_fmt: str, cancel: threading.Event | None = None,
            on_progress: Callable[[float], None] | None = None,
            engine: Engine | None = None) -> Result:
    """Convert `src` to `dst_fmt`, or run a tool ("tool:..."); a group tool gets a list."""
    from whirl.tools import TOOLS

    srcs = [Path(f) for f in src] if isinstance(src, list) else [Path(src)]
    src, cancel = srcs[0], cancel or threading.Event()
    tool = TOOLS.get(dst_fmt)
    fail = lambda msg: Result(src, dst_fmt, "failed", message=msg)  # noqa: E731
    fmts = []
    for f in srcs:
        if not f.is_file():
            return fail(_("File not found: {file}").format(file=f.name))
        if not os.access(f, os.R_OK):
            return fail(_("Cannot read the file (no permission): {file}").format(file=f.name))
        fmt = formats.detect(f)
        if fmt is None:
            return fail(_("File type not recognized: {file}").format(file=f.name))
        fmts.append(fmt)
    fmt = fmts[0]
    if tool:
        bad = next((f for f in fmts if f.id not in tool.inputs), None) if tool.inputs else None
        if bad:
            return fail(_("{tool}: not for {format} files").format(tool=tool.label, format=bad.label))
        if not tool.available():
            return fail(_("{tool} needs '{package}'").format(tool=tool.label, package=tool.package))
        engine, out_fmt, stem = tool, tool.out(fmt.id), tool.stem(srcs)
        argv = lambda tmp: tool.run(srcs, tmp, fmt.id)  # noqa: E731
        name = tool.name or tool.label
    else:
        if fmt.id == dst_fmt:
            return Result(src, dst_fmt, "skipped", message=_("Already {format}").format(format=fmt.label))
        engine = engine or engine_for(fmt.id, dst_fmt)
        if engine is None:
            return fail(_("No installed tool for {source} → {target}").format(source=fmt.label, target=dst_fmt.upper()))
        out_fmt, stem = dst_fmt, formats.out_name(src)
        argv = lambda tmp: engine.command(src, tmp, fmt.id, dst_fmt)  # noqa: E731
        name = engine.name
    folder = src.parent
    if not os.access(folder, os.W_OK):
        return fail(_("Cannot write to the folder: {folder}").format(folder=folder))

    ext = formats.FORMATS[out_fmt].extensions[0]
    multi = engine.multi(fmt.id, out_fmt)
    tmp = folder / f".{stem}.whirl-{secrets.token_hex(4)}.part" if multi else \
        folder / f".{stem}.whirl-{secrets.token_hex(4)}.part.{ext}"
    duration = engine.duration(src) if on_progress else None
    errlog = tempfile.TemporaryFile()
    try:
        if multi:
            tmp.mkdir()
        proc = subprocess.Popen(argv(tmp), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errlog,
                                text=True, start_new_session=True)
    except OSError as exc:
        errlog.close()
        shutil.rmtree(tmp, ignore_errors=True)
        return fail(_("Could not start {program}: {error}").format(program=name, error=exc))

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
                return Result(src, dst_fmt, "cancelled", message=_("Cancelled"))
        reader.join(1)
        if proc.returncode != 0:
            errlog.seek(0)
            lines = errlog.read().decode(errors="replace").strip().splitlines()
            return fail(f"{name}: {lines[-1] if lines else _('exit code {code}').format(code=proc.returncode)}")
        made = sorted(tmp.iterdir()) if multi else [tmp] if tmp.is_file() else []
        if not made or any(f.stat().st_size == 0 for f in made):
            return fail(_("{program} produced no output").format(program=name))
        for f in made:
            if not formats.verify(f, out_fmt):
                got = formats.sniff(f)
                return fail(_("Could not verify the output: expected {expected}, got {got}").format(expected=out_fmt.upper(), got=got or _("unknown")))
        if multi and len(made) == 1:
            out = _publish(made[0], folder, stem, ext)
        else:
            # "rapor JPG" for a conversion; a tool's suffix already names it: "rapor (sayfalar)"
            name = f"{stem} {out_fmt.upper()}" if multi and not tool else stem
            out = _publish(tmp, folder, name, "" if multi else ext)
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
        shutil.rmtree(tmp, ignore_errors=True) if multi else tmp.unlink(missing_ok=True)


def can_undo(r: Result) -> bool:
    """Undo only touches an output that is unchanged since Whirl created it."""
    if r.status != "ok" or not r.output or not r.stamp:
        return False
    try:
        st = r.output.stat()
    except OSError:
        return False
    return (st.st_size, st.st_mtime_ns) == r.stamp
