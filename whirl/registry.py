"""Which targets to offer for a set of files, and which engine runs each conversion."""

from __future__ import annotations

from dataclasses import dataclass

from whirl.engines import ENGINES, Engine
from whirl.formats import FORMATS


@dataclass(frozen=True)
class Target:
    fmt: str  # format id, or a tool/action id ("tool:compress", "act:path")
    missing: str = ""  # package(s) to install; "" means ready
    label: str = ""  # tools and actions only; formats use formats.FORMATS
    icon: str = ""

    @property
    def ready(self) -> bool:
        return not self.missing


def engine_for(src: str, dst: str, engines: list[Engine] = ENGINES) -> Engine | None:
    return next((e for e in engines if dst in e.targets(src) and e.available()), None)


def targets_for(src_fmts: set[str], engines: list[Engine] = ENGINES) -> list[Target]:
    """Targets every selected file can reach. Files already in the target format are
    skipped at run time, but at least one file must need converting. A conversion only
    an unavailable engine knows is still offered, marked with the package to install."""
    out = []
    for dst in FORMATS:
        todo = src_fmts - {dst}
        if not todo:
            continue
        missing = set()
        for src in todo:
            capable = [e for e in engines if dst in e.targets(src)]
            if not capable:
                break
            if not any(e.available() for e in capable):
                missing.add(capable[0].package)
        else:
            out.append(Target(dst, ", ".join(sorted(missing))))
    return out
