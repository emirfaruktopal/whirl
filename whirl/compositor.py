"""Sway, Hyprland, labwc, Wayfire and COSMIC: their own bindings catch the lone
Shift/Ctrl/Alt taps (install.sh adds them) and call Wheel with the class "tap"; this
asks the compositor which window the tap was over. GNOME: install.sh adds a Shell
extension (Shift only)."""

from __future__ import annotations

import json
import os
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path

from whirl import wayland


@dataclass
class Window:
    window_class: str
    pid: int
    x: int | None = None  # cursor, in global coordinates
    y: int | None = None


def _json(argv: list[str]):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        return None
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except json.JSONDecodeError:
        return None


def _sway_focused(node: dict) -> dict | None:
    if node.get("focused"):
        return node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        found = _sway_focused(child)
        if found:
            return found
    return None


def gnome() -> bool:
    return "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()


def cosmic() -> bool:
    return "COSMIC" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()


def hooked() -> bool:
    """True when install.sh hooked the running compositor up to Whirl."""
    if gnome():
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        return (data / "gnome-shell" / "extensions" / "whirl@emirfaruktopal.github.io").is_dir()
    conf = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        paths = [conf / "hypr" / "hyprland.lua", conf / "hypr" / "hyprland.conf"]
    elif os.environ.get("SWAYSOCK"):
        paths = [conf / "sway" / "config"]
    elif os.environ.get("LABWC_PID") or "labwc" in desktop:
        paths = [conf / "labwc" / "rc.xml"]
    elif os.environ.get("WAYFIRE_CONFIG_FILE") or "wayfire" in desktop:
        # Wayfire sets WAYFIRE_CONFIG_FILE for its children; started from a tty it sets no desktop name.
        paths = [Path(os.environ.get("WAYFIRE_CONFIG_FILE") or conf / "wayfire.ini"), conf / "wayfire" / "wayfire.ini"]
    elif cosmic():
        paths = [conf / "cosmic" / "com.system76.CosmicSettings.Shortcuts" / "v1" / "custom"]
    else:
        return False
    # Sway and Hyprland include a whirl.* file; the others name the D-Bus service inline.
    return any(p.is_file() and ("/whirl." in (t := p.read_text()) or "org.whirl.Whirl" in t) for p in paths)


def active_window() -> Window | None:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        win = _json(["hyprctl", "-j", "activewindow"])
        if not win:
            return None
        out = Window(win.get("class", ""), int(win.get("pid", 0)))
        pos = _json(["hyprctl", "-j", "cursorpos"])
        if pos:
            out.x, out.y = pos["x"], pos["y"]
        return out
    if os.environ.get("SWAYSOCK"):
        tree = _json(["swaymsg", "-t", "get_tree", "-r"])
        node = _sway_focused(tree) if tree else None
        if not node:
            return None
        # Sway's IPC has no cursor position: the wheel opens in the middle of the screen.
        cls = node.get("app_id") or (node.get("window_properties") or {}).get("class", "")
        return Window(cls or "", int(node.get("pid") or 0))
    if os.environ.get("WAYLAND_DISPLAY"):
        try:
            app_id = wayland.focused_app_id()
        except (OSError, struct.error):
            return None
        return Window(app_id, 0) if app_id else None  # neither pid nor cursor position
    return None
