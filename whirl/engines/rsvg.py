from __future__ import annotations

from whirl.engines.base import Engine


class Rsvg(Engine):
    name = "librsvg"
    binaries = ("rsvg-convert",)
    package = "librsvg"
    conversions = {"svg": frozenset({"png", "pdf"})}

    def command(self, src, dst, src_fmt, dst_fmt):
        return ["rsvg-convert", "--format", dst_fmt, "--output", str(dst), "--", str(src)]
