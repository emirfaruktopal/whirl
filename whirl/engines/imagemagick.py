from __future__ import annotations

from pathlib import Path

from whirl.engines.base import Engine

_OUT = frozenset({"png", "jpg", "webp", "avif", "tiff", "gif", "bmp", "ico", "heic", "pdf"})
_IN = ("png", "jpg", "webp", "avif", "tiff", "gif", "bmp", "ico", "heic", "svg")
_ANIMATED = {"gif", "webp"}  # only these keep every frame
_NO_ALPHA = {"jpg", "bmp"}


class ImageMagick(Engine):
    name = "ImageMagick"
    binaries = ("magick",)
    package = "imagemagick"
    conversions = {s: _OUT - {s} for s in _IN}

    def command(self, src, dst, src_fmt, dst_fmt):
        # Absolute paths with an explicit output coder: a file called "msl:x" or "-x"
        # can never be read as a coder or an option.
        source = f"{src_fmt.upper()}:{Path(src).resolve()}"
        if dst_fmt not in _ANIMATED:
            source += "[0]"
        argv = ["magick", source]
        if dst_fmt in _NO_ALPHA:
            argv += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
        if dst_fmt == "ico":
            argv += ["-define", "icon:auto-resize=256,128,64,48,32,16"]
        if dst_fmt in ("jpg", "heic", "avif", "webp"):
            argv += ["-quality", "90"]
        return argv + [f"{dst_fmt.upper()}:{Path(dst).resolve()}"]
