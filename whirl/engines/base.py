"""Engine: one external command-line tool.

An engine only declares what it converts and builds the argv. Temp files, cancelling,
progress and publishing belong to whirl/convert.py, so adding a tool stays small.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

HELPER = [sys.executable, str(Path(__file__).parent.parent / "helpers.py")]


class Engine:
    name = ""
    binaries: tuple[str, ...] = ()  # all must be on PATH
    package = ""  # Arch/CachyOS package to suggest when a binary is missing
    conversions: dict[str, frozenset[str]] = {}  # source id -> target ids

    def available(self) -> bool:
        return all(shutil.which(b) for b in self.binaries)

    def targets(self, src: str) -> frozenset[str]:
        return self.conversions.get(src, frozenset())

    def multi(self, src: str, dst: str) -> bool:
        """True when the output is a folder of files (every page of a PDF)."""
        return False

    def command(self, src: Path, dst: Path, src_fmt: str, dst_fmt: str) -> list[str]:
        raise NotImplementedError

    def duration(self, src: Path) -> float | None:
        """Length in seconds, when the engine reports progress against it."""
        return None

    def progress(self, line: str, duration: float) -> float | None:
        """Fraction 0..1 parsed from one stdout line, or None."""
        return None
