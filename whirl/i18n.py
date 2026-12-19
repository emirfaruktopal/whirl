"""Interface language. The English text is the key; whirl/locale/<language>.json maps it
to a translation, and missing entries stay English. The language is the one chosen in the
settings panel, else the desktop's, from the usual locale variables. No Qt."""

from __future__ import annotations

import configparser
import json
import os
from pathlib import Path

LOCALE = Path(__file__).with_name("locale")
# Codes that share a catalog: Chinese by script, Norwegian Nynorsk and the old "no" with Bokmål.
ALIASES = {"zh": "zh_CN", "zh_SG": "zh_CN", "zh_HK": "zh_TW", "zh_MO": "zh_TW", "no": "nb", "nn": "nb"}
# Each language in its own name, as the settings panel lists them.
NAMES = {"en": "English", "tr": "Türkçe", "de": "Deutsch", "fr": "Français", "es": "Español", "it": "Italiano",
         "pt": "Português", "ru": "Русский", "uk": "Українська", "pl": "Polski", "nl": "Nederlands",
         "cs": "Čeština", "sv": "Svenska", "da": "Dansk", "nb": "Norsk bokmål", "fi": "Suomi", "hu": "Magyar",
         "ro": "Română", "el": "Ελληνικά", "id": "Bahasa Indonesia", "ja": "日本語", "zh_CN": "简体中文",
         "zh_TW": "繁體中文", "ko": "한국어"}
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "whirl" / "whirl.conf"


def languages(environ=os.environ) -> list[str]:
    """Wanted languages, best first, as gettext reads them: "pt_BR.UTF-8" gives pt_BR, pt."""
    main = next((environ[v] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if environ.get(v)), "")
    wanted = (environ.get("LANGUAGE", "").split(":") if main not in ("C", "POSIX") else []) + [main]
    out = []
    for name in wanted:
        code = name.split(".")[0].split("@")[0]
        for candidate in (code, code.split("_")[0]):
            if candidate and candidate not in out:
                out.append(candidate)
    return out


def load(wanted: list[str]) -> tuple[str, dict[str, str]]:
    for code in wanted:
        if code in ("en", "C", "POSIX"):
            break
        path = LOCALE / f"{ALIASES.get(code, code)}.json"
        if path.is_file():
            return code, json.loads(path.read_text(encoding="utf-8"))
    return "en", {}


def chosen(conf: Path = CONF) -> str:
    """The language picked in the settings panel (QSettings writes this ini file), or ""."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(conf, encoding="utf-8")
    except configparser.Error:
        return ""
    return parser.get("General", "language", fallback="")


LANGUAGE, _catalog = load([c for c in [chosen()] if c] + languages())


def _(text: str) -> str:
    return _catalog.get(text) or text


if __name__ == "__main__":  # used by install.sh: python3 whirl/i18n.py TEXT
    import sys
    print(_(sys.argv[1]))
