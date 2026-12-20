"""Adds or removes Whirl's lone-key bindings in labwc, Wayfire and COSMIC configs, which
have no include directive. Every line added names org.whirl.Whirl, or is one of Wayfire's
binding_whirl_* keys or exactly AUTOSTART, so removal drops just those lines. No Qt.

Used by install.sh: python3 whirl/hooks.py add|remove labwc|wayfire|cosmic FILE TAP
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MARK = "org.whirl.Whirl"
KEYS = (("convert", "Shift_L", "<shift>", "Shift"), ("tools", "Control_L", "<ctrl>", "Ctrl"),
        ("actions", "Alt_L", "<alt>", "Alt"))
AUTOSTART = "whirl = whirl"


def labwc(text: str, tap: str) -> str:
    # onRelease fires only when no other key came between press and release.
    binds = "".join(f'    <keybind key="{key}" onRelease="yes"><action name="Execute" '
                    f'command="{tap} {mode} tap 0 0 0 none"/></keybind>\n' for mode, key, _, _ in KEYS)
    # labwc drops its default keybinds once any keybind is set, unless asked to keep them.
    default = f"    <default /><!-- {MARK} -->\n"
    if not text.strip():
        text = '<?xml version="1.0"?>\n<labwc_config>\n</labwc_config>\n'
    if (m := re.search(r"<keyboard\b[^>]*>", text)):
        end_tag = text.find("</keyboard>", m.end())
        section = text[m.end():] if end_tag == -1 else text[m.end():end_tag]
        keep = "" if "<keybind" in section or "<default" in section else default
        if (nl := re.match(r"[^\n<]*\n", text[m.end():])):
            insert_at = m.end() + nl.end()
            return text[:insert_at] + keep + binds + text[insert_at:]
        return text[:m.end()] + "\n" + keep + binds + text[m.end():]
    end = text.rindex("</labwc_config>")
    return text[:end] + f"  <keyboard>\n{default}{binds}  </keyboard>\n" + text[end:]


def wayfire(text: str, tap: str) -> str:
    lines = [f"binding_whirl_{mode} = {binding}\ncommand_whirl_{mode} = {tap} {mode} tap 0 0 0 none\n"
             for mode, _, binding, _ in KEYS]
    text = _in_section(text, "command", "".join(lines))
    return _in_section(text, "autostart", AUTOSTART + "\n")


def _in_section(text: str, section: str, lines: str) -> str:
    if (m := re.search(rf"^\[{section}\][^\n]*\n?", text, re.M)):
        head = text[:m.end()] if text[:m.end()].endswith("\n") else text[:m.end()] + "\n"
        return head + lines + text[m.end():]
    return (text if not text or text.endswith("\n") else text + "\n") + f"\n[{section}]\n{lines}"


def cosmic(text: str, tap: str) -> str:
    # Left and right are not told apart: COSMIC binds the modifier, not the key.
    entries = "".join(f'    (modifiers: [{mod}]): Spawn("{tap} {mode} tap 0 0 0 none"),\n'
                      for mode, _, _, mod in KEYS)
    if not text.strip():
        text = "{\n}\n"
    start = text.index("{") + 1
    return text[:start] + "\n" + entries + text[start:].lstrip("\n")


def remove(text: str) -> str:
    text = "".join(line for line in text.splitlines(keepends=True)
                   if MARK not in line and line.strip() != AUTOSTART
                   and not line.startswith("binding_whirl_"))
    return re.sub(r"\n\[autostart\]\n(?=\[|\Z)", "", text)  # the section wayfire() added, now empty


def main(argv: list[str]) -> None:
    action, kind, path = argv[:3]
    file = Path(path)
    text = file.read_text() if file.exists() else ""
    if action == "remove":
        if text:
            file.write_text(remove(text))
        return
    if MARK in text:
        text = remove(text)  # reinstall: replace the old lines
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text({"labwc": labwc, "wayfire": wayfire, "cosmic": cosmic}[kind](text, argv[3]))


if __name__ == "__main__":
    main(sys.argv[1:])
