from __future__ import annotations

from pathlib import Path

from whirl.engines.base import Engine

_OUT = frozenset({"png", "jpg", "webp", "avif", "tiff", "gif", "bmp", "ico"})
_IN = ("png", "jpg", "webp", "avif", "tiff", "gif", "bmp", "ico", "heic")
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
        source = str(Path(src).resolve())
        if dst_fmt not in _ANIMATED or src_fmt == "pdf":
            source += "[0]"
        argv = ["magick"] + (["-density", "150"] if src_fmt == "pdf" else []) + [source]
        if dst_fmt in _NO_ALPHA:
            argv += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
        if dst_fmt == "ico":
            argv += ["-define", "icon:auto-resize=256,128,64,48,32,16"]
        if dst_fmt == "jpg":
            argv += ["-quality", "90"]
        return argv + [f"{dst_fmt.upper()}:{Path(dst).resolve()}"]


class ImageMagickPdf(ImageMagick):
    """First PDF page to an image; ImageMagick reads PDF through Ghostscript."""

    name = "ImageMagick + Ghostscript"
    binaries = ("magick", "gs")
    package = "ghostscript"
    conversions = {"pdf": frozenset({"png", "jpg", "webp"})}
