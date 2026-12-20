"""Ctrl wheel (tools) and Alt wheel (actions).

A tool is an Engine that edits instead of converting: same temp file, verification
and no-overwrite publishing in convert.py. Its output gets a suffix ("photo (small).jpg").
Actions (send, shelf, copy, move, path, terminal) are run by the app; only zip goes
through convert.py, because it creates a file.
"""

from __future__ import annotations

from pathlib import Path

from whirl.engines.base import HELPER, Engine
from whirl.engines.ffmpeg import _ARGS, FFmpeg
from whirl.i18n import _
from whirl.registry import Target

_RASTER = frozenset({"png", "jpg", "webp", "avif", "tiff", "bmp", "heic"})
_VIDEO = frozenset({"mp4", "mkv", "mov", "webm", "avi", "wmv"})
_AUDIO = frozenset({"mp3", "m4a", "wav", "flac", "aac", "ogg", "opus", "aiff", "wma"})


def _abs(p) -> str:
    return str(Path(p).resolve())


class Tool(Engine):
    id = ""
    label = ""
    icon = ""  # theme icon name
    suffix = ""
    inputs: frozenset[str] = frozenset()
    group = False  # one output from all the files
    min_files = 1
    is_multi = False

    def out(self, src_fmt: str) -> str:
        return src_fmt

    def stem(self, srcs: list[Path]) -> str:
        from whirl.formats import out_name
        return f"{out_name(srcs[0])} ({self.suffix})"

    def multi(self, src, dst):
        return self.is_multi

    def run(self, srcs: list[Path], dst: Path, src_fmt: str) -> list[str]:
        raise NotImplementedError


class _Magick(Tool):
    binaries, package, inputs = ("magick",), "imagemagick", _RASTER
    ops: list[str] = []

    def run(self, srcs, dst, src_fmt):
        return ["magick", f"{src_fmt.upper()}:{_abs(srcs[0])}[0]", *self.ops, f"{src_fmt.upper()}:{_abs(dst)}"]


class Compress(_Magick):
    id, label, icon, suffix = "tool:compress", _("Compress"), "archive-insert", _("compressed")
    ops = ["-strip", "-quality", "75", "-define", "png:compression-level=9"]


class Half(_Magick):
    id, label, icon, suffix = "tool:half", _("Halve the size"), "transform-scale", _("small")
    ops = ["-resize", "50%"]


class Rotate(_Magick):
    id, label, icon, suffix = "tool:rotate", _("Rotate 90°"), "object-rotate-right", _("rotated")
    ops = ["-auto-orient", "-rotate", "90"]


class ImagesToPdf(Tool):
    id, label, icon, suffix = "tool:topdf", _("Make one PDF"), "application-pdf", "pdf"
    binaries, package, inputs, group = ("magick",), "imagemagick", _RASTER | {"gif"}, True

    def out(self, src_fmt):
        return "pdf"

    def run(self, srcs, dst, src_fmt):
        return ["magick", *(f"{_abs(s)}[0]" for s in srcs), f"PDF:{_abs(dst)}"]


class PdfCompress(Tool):
    id, label, icon, suffix = "tool:pdf-compress", _("Compress"), "archive-insert", _("compressed")
    binaries, package, inputs = ("gs",), "ghostscript", frozenset({"pdf"})

    def run(self, srcs, dst, src_fmt):
        return ["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook",
                f"-sOutputFile={_abs(dst)}", "--", _abs(srcs[0])]


class PdfMerge(Tool):
    id, label, icon, suffix = "tool:pdf-merge", _("Merge"), "merge", _("merged")
    binaries, package, inputs, group, min_files = ("pdfunite",), "poppler", frozenset({"pdf"}), True, 2

    def run(self, srcs, dst, src_fmt):
        return ["pdfunite", *map(_abs, srcs), _abs(dst)]


class PdfSplit(Tool):
    id, label, icon, suffix = "tool:pdf-split", _("Split into pages"), "edit-cut", _("pages")
    binaries, package, inputs, is_multi = ("pdfseparate",), "poppler", frozenset({"pdf"}), True

    def run(self, srcs, dst, src_fmt):
        folder = _abs(dst).replace("%", "%%")
        stem = srcs[0].stem.replace("%", "%%")
        return ["pdfseparate", _abs(srcs[0]), str(Path(folder, f"{stem}-%d.pdf"))]


class _FF(Tool, FFmpeg):
    """FFmpeg tool: progress from the same -progress stream as conversions."""

    binaries, package = ("ffmpeg", "ffprobe"), "ffmpeg"
    args: list[str] = []

    def run(self, srcs, dst, src_fmt):
        return ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-n", "-i", f"file:{_abs(srcs[0])}",
                *self.ffargs(src_fmt), "-progress", "pipe:1", "-nostats", f"file:{_abs(dst)}"]

    def ffargs(self, src_fmt: str) -> list[str]:
        return self.args


class VideoCompress(_FF):
    id, label, icon, suffix, inputs = "tool:video-compress", _("Compress"), "archive-insert", _("compressed"), _VIDEO
    args = ["-c:v", "libx264", "-crf", "28", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]

    def out(self, src_fmt):
        return "mp4"


class Mute(_FF):
    id, label, icon, suffix, inputs = "tool:mute", _("Remove the sound"), "audio-volume-muted", _("muted"), _VIDEO
    args = ["-map", "0:v", "-c", "copy", "-an"]


class Frame(_FF):
    id, label, icon, suffix, inputs = "tool:frame", _("Grab a frame"), "camera-photo", _("frame"), _VIDEO
    args = ["-vf", "thumbnail", "-frames:v", "1", "-update", "1"]  # a representative early frame

    def out(self, src_fmt):
        return "png"


class VideoRotate(_FF):
    id, label, icon, suffix, inputs = "tool:video-rotate", _("Rotate 90°"), "object-rotate-right", _("rotated"), _VIDEO

    def ffargs(self, src_fmt):
        return ["-vf", "transpose=1", *_ARGS[src_fmt]]


class Normalize(_FF):
    id, label, icon, suffix, inputs = "tool:normalize", _("Even out the volume"), "audio-volume-high", _("normalized"), _AUDIO

    def ffargs(self, src_fmt):
        return ["-af", "loudnorm", "-ar", "48000", *_ARGS[src_fmt]]  # loudnorm outputs 192 kHz


class AudioCompress(_FF):
    id, label, icon, suffix, inputs = "tool:audio-compress", _("Compress (MP3)"), "archive-insert", _("compressed"), _AUDIO
    args = ["-vn", "-c:a", "libmp3lame", "-b:a", "128k"]

    def out(self, src_fmt):
        return "mp3"


class StripTags(_FF):
    id, label, icon, suffix, inputs = "tool:strip", _("Remove the tags"), "edit-clear", _("untagged"), _AUDIO
    args = ["-map", "0:a", "-map_metadata", "-1", "-c", "copy"]


class Zip(Tool):
    id, label, icon, group = "tool:zip", _("Make a zip"), "application-zip", True

    def available(self):
        return True

    def out(self, src_fmt):
        return "zip"

    def stem(self, srcs):
        from whirl.formats import out_name
        return out_name(srcs[0]) if len(srcs) == 1 else _("Archive")

    def run(self, srcs, dst, src_fmt):
        return HELPER + ["zip", _abs(dst), *map(_abs, srcs)]


TOOLS: dict[str, Tool] = {t.id: t for t in [
    Compress(), Half(), Rotate(), ImagesToPdf(), PdfCompress(), PdfMerge(), PdfSplit(),
    VideoCompress(), Mute(), Frame(), VideoRotate(), AudioCompress(), Normalize(), StripTags(), Zip()]}

# (id, label, theme icon, binary needed, package)
ACTIONS = [
    ("act:send", _("Send to phone"), "kdeconnect", "kdeconnect-cli", "kdeconnect"),
    ("act:shelf", _("Put on the shelf"), "window-pin", "", ""),
    ("act:copy", _("Copy…"), "edit-copy", "", ""),
    ("act:move", _("Move…"), "edit-move", "", ""),
    ("act:path", _("Copy the path"), "edit-copy-path", "", ""),
    ("act:terminal", _("Terminal"), "utilities-terminal", "", ""),
]

# Terminal emulators and how each is told where to start; the rest start in their cwd.
TERMINALS = [("konsole", ["--workdir"]), ("gnome-terminal", ["--working-directory"]), ("ptyxis", ["-d"]),
             ("kgx", ["--working-directory"]), ("xfce4-terminal", ["--working-directory"]),
             ("mate-terminal", ["--working-directory"]), ("tilix", ["--working-directory"]),
             ("lxterminal", ["--working-directory"]), ("kitty", ["--directory"]),
             ("alacritty", ["--working-directory"]), ("foot", ["--working-directory"]),
             ("wezterm", ["start", "--cwd"]), ("x-terminal-emulator", []), ("xterm", [])]


def terminal(folder: Path) -> list[str] | None:
    """argv that opens the user's terminal in folder: $TERMINAL first, then the first
    one installed, preferring the desktop's own."""
    import os
    import shutil
    known = dict(TERMINALS)
    own = os.environ.get("TERMINAL", "")
    names = ([own] if own else []) + [n for n, _ in TERMINALS]
    for name in names:
        if shutil.which(name):
            flag = known.get(os.path.basename(name), [])
            return [name, *flag, str(folder)] if flag else [name]
    return None


def _target(t: Tool) -> Target:
    return Target(t.id, "" if t.available() else t.package, t.label, t.icon)


def tools_for(src_fmts: list[str]) -> list[Target]:
    """Tools every file can go through; group tools also need enough files."""
    return [_target(t) for t in TOOLS.values()
            if t.id != "tool:zip" and src_fmts and all(f in t.inputs for f in src_fmts)
            and (len(src_fmts) >= t.min_files)]


def actions_for(n_files: int) -> list[Target]:
    import shutil
    acts = [Target(i, pkg if b and not shutil.which(b) else "", label, icon) for i, label, icon, b, pkg in ACTIONS]
    if terminal(Path.home()) is None:
        acts = [a for a in acts if a.fmt != "act:terminal"]
    return acts + [_target(TOOLS["tool:zip"])] if n_files else []
