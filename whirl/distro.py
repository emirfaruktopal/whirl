"""Package names and install commands for the running distribution. No Qt.

Engines name their tools by the Arch package; this maps them to the distribution's
own names so the hint shown to the user can be pasted as it is.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

if __package__:
    from whirl.i18n import _
else:  # run by path from install.sh
    from i18n import _

# Arch name -> {family: names}. A family not listed uses the Arch name. openSUSE names
# Python modules after the interpreter's version: {py} becomes python313 and so on.
_NAMES = {
    "pyside6": {"debian": "python3-pyside6.qtwidgets python3-pyside6.qtdbus", "fedora": "python3-pyside6",
                "suse": "{py}-pyside6"},
    "ffmpeg": {"fedora": "ffmpeg-free"},
    "glib2": {"debian": "libglib2.0-bin", "suse": "glib2-tools"},
    "imagemagick": {"fedora": "ImageMagick", "suse": "ImageMagick"},
    "librsvg": {"debian": "librsvg2-bin", "fedora": "librsvg2-tools", "suse": "rsvg-convert"},
    "poppler": {"debian": "poppler-utils", "fedora": "poppler-utils", "suse": "poppler-tools"},
    "libreoffice-fresh": {"debian": "libreoffice", "fedora": "libreoffice", "suse": "libreoffice"},
    "pandoc-cli": {"debian": "pandoc", "fedora": "pandoc", "suse": "pandoc"},
    "libarchive": {"debian": "libarchive-tools", "fedora": "bsdtar", "suse": "bsdtar"},
    "kdeconnect": {"fedora": "kde-connect", "suse": "kdeconnect-kde"},
    "libnotify": {"debian": "libnotify-bin", "suse": "libnotify-tools"},
    "python-xlib": {"debian": "python3-xlib", "fedora": "python3-xlib", "suse": "{py}-python-xlib"},
}
_INSTALL = {"arch": "sudo pacman -S --needed", "debian": "sudo apt install", "fedora": "sudo dnf install",
            "suse": "sudo zypper install"}


def family(os_release: str | None = None) -> str:
    """arch, debian, fedora, suse, or "" when unknown (ID and ID_LIKE of os-release)."""
    if os_release is None:
        try:
            os_release = Path("/etc/os-release").read_text()
        except OSError:
            os_release = ""
    ids = []
    for line in os_release.splitlines():
        key, _, value = line.partition("=")
        if key in ("ID", "ID_LIKE"):
            ids += value.strip().strip('"').split()
    for fam, members in (("arch", {"arch", "cachyos", "manjaro", "endeavouros"}),
                         ("debian", {"debian", "ubuntu", "linuxmint", "pop"}),
                         ("fedora", {"fedora", "rhel", "centos"}),
                         ("suse", {"suse", "opensuse", "opensuse-tumbleweed", "opensuse-leap"})):
        if members & set(ids):
            return fam
    for fam, tool in (("arch", "pacman"), ("debian", "apt"), ("fedora", "dnf"), ("suse", "zypper")):
        if shutil.which(tool):
            return fam
    return ""


def packages(arch_names: str, fam: str | None = None) -> str:
    """'libreoffice-fresh, pandoc-cli' -> 'libreoffice pandoc' on Debian."""
    fam = family() if fam is None else fam
    py = f"python{sys.version_info.major}{sys.version_info.minor}"
    return " ".join(_NAMES.get(n, {}).get(fam, n) for n in arch_names.replace(",", " ").split()).replace("{py}", py)


def install_hint(arch_names: str, fam: str | None = None) -> str:
    fam = family() if fam is None else fam
    names = packages(arch_names, fam)
    return f"{_INSTALL[fam]} {names}" if fam in _INSTALL else _("Install with your package manager: {packages}").format(packages=names)


if __name__ == "__main__":  # used by install.sh: python3 whirl/distro.py PKG...
    import sys
    print(install_hint(" ".join(sys.argv[1:])))
