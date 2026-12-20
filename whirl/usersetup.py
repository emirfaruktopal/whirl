"""Per-user desktop setup: the lone Shift/Ctrl/Alt bindings of Sway, Hyprland, labwc,
Wayfire and COSMIC, their autostart lines, and the GNOME Shell extension. Run by
install.sh, and by Whirl itself at its first start after an install or update, so a
distribution package needs no install step from the user. No Qt.

Used by install.sh: python3 whirl/usersetup.py add|remove
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
from pathlib import Path

if __package__:
    from whirl import hooks
    from whirl.i18n import _
else:  # run by path from install.sh
    import hooks
    from i18n import _

# A tap calls the running Whirl directly: starting Python per tap would be slow.
TAP = "gdbus call --session --dest org.whirl.Whirl --object-path /Whirl --method org.whirl.Whirl.Wheel"
UUID = "whirl@emirfaruktopal.github.io"
GNOME_SOURCE = Path(__file__).with_name("gnome")
SYSTEM_EXTENSIONS = Path("/usr/share/gnome-shell/extensions")


def _conf() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def _data() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def _paths() -> dict[str, Path]:
    conf = _conf()
    wayfire = conf / "wayfire" / "wayfire.ini"
    return {
        "sway": conf / "sway" / "config",
        "hypr": conf / "hypr" / "hyprland.conf",
        "hypr_lua": conf / "hypr" / "hyprland.lua",
        "labwc": conf / "labwc" / "rc.xml",
        "labwc_autostart": conf / "labwc" / "autostart",
        "wayfire": wayfire if wayfire.is_file() else conf / "wayfire.ini",
        "cosmic": conf / "cosmic" / "com.system76.CosmicSettings.Shortcuts" / "v1" / "custom",
        "extension": _data() / "gnome-shell" / "extensions" / UUID,
    }


def _includes() -> dict[str, tuple[Path, str]]:
    """Config file -> (Whirl's own file, the line that pulls it in)."""
    conf = _conf()
    return {"sway": (conf / "sway" / "whirl.conf", f"include {conf}/sway/whirl.conf"),
            "hypr": (conf / "hypr" / "whirl.conf", f"source = {conf}/hypr/whirl.conf"),
            "hypr_lua": (conf / "hypr" / "whirl.lua", f'pcall(dofile, "{conf}/hypr/whirl.lua")')}


def add_line(file: Path, line: str) -> None:
    text = file.read_text() if file.exists() else ""
    if line in text.splitlines():
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text + ("" if not text or text.endswith("\n") else "\n") + line + "\n")


def remove_line(file: Path, line: str) -> None:
    if file.is_file() and line in (lines := file.read_text().splitlines()):
        file.write_text("".join(x + "\n" for x in lines if x != line))


def _sway() -> str:
    return "\n".join([
        "exec whirl",
        f"bindsym --release Shift_L exec {TAP} convert tap 0 0 0 none",
        f"bindsym --release Control_L exec {TAP} tools tap 0 0 0 none",
        f"bindsym --release Alt_L exec {TAP} actions tap 0 0 0 none",
        # A fullscreen window hides the windows behind it; float the wheel over them instead.
        'for_window [app_id="^whirl$" title="^Whirl wheel"] floating enable, fullscreen disable, border none, '
        "resize set width 100 ppt height 100 ppt, move position 0 0",
        'for_window [app_id="^whirl$" title="^Whirl shelf"] floating enable, sticky enable', ""])


def _hypr_lua() -> str:
    return "\n".join([
        'hl.on("hyprland.start", function() hl.exec_cmd("whirl") end)',
        f'hl.bind("Shift_L", hl.dsp.exec_cmd("{TAP} convert tap 0 0 0 none"), {{ release = true }})',
        f'hl.bind("Control_L", hl.dsp.exec_cmd("{TAP} tools tap 0 0 0 none"), {{ release = true }})',
        f'hl.bind("Alt_L", hl.dsp.exec_cmd("{TAP} actions tap 0 0 0 none"), {{ release = true }})',
        # A fullscreen window hides the windows behind it; float the wheel over them instead.
        'hl.window_rule({ name = "whirl-wheel", match = { class = "whirl", title = "Whirl wheel.*" },',
        '    float = true, suppress_event = "fullscreen", move = "0 0", size = "monitor_w monitor_h",',
        "    no_anim = true, border_size = 0, rounding = 0, no_shadow = true, no_blur = true })",
        'hl.window_rule({ name = "whirl-shelf", match = { class = "whirl", title = "Whirl shelf.*" },',
        "    float = true, pin = true })", ""])


def _hypr() -> str:
    return "\n".join([
        "exec-once = whirl",
        f"bindr = SHIFT, Shift_L, exec, {TAP} convert tap 0 0 0 none",
        f"bindr = CTRL, Control_L, exec, {TAP} tools tap 0 0 0 none",
        f"bindr = ALT, Alt_L, exec, {TAP} actions tap 0 0 0 none", ""])


def _gsettings(*args: str) -> str | None:
    try:
        r = subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _gnome_enabled(on: bool) -> None:
    current = _gsettings("get", "org.gnome.shell", "enabled-extensions")
    if current is None:
        return
    try:
        parsed = ast.literal_eval(current.removeprefix("@as "))
    except (SyntaxError, ValueError):
        return
    if not isinstance(parsed, (list, tuple)):
        return
    names = [n for n in parsed if n != UUID]
    _gsettings("set", "org.gnome.shell", "enabled-extensions", str(names + [UUID] if on else names))


def gnome_extension_installed() -> bool:
    return _paths()["extension"].is_dir() or (SYSTEM_EXTENSIONS / UUID).is_dir()


def add() -> list[str]:
    """Sets up every desktop found; returns what was done, for the user."""
    p, inc, done = _paths(), _includes(), []
    # Sway and Hyprland neither run XDG autostart nor let an app watch the keyboard, but
    # their own release bindings fire on a lone modifier tap. Hyprland 0.57 and later read
    # only hyprland.lua; older ones read hyprland.conf.
    for key, text, name, reload in (("sway", _sway, "Sway", "swaymsg reload"),
                                    ("hypr_lua", _hypr_lua, "Hyprland", "hyprctl reload"),
                                    ("hypr", _hypr, "Hyprland (hyprland.conf)", "")):
        if p[key].is_file():
            own, line = inc[key]
            own.write_text(text())
            add_line(p[key], line)
            done.append(_("%s: shortcuts added (%s applies them now)") % (name, reload) if reload
                        else _("%s: shortcuts added") % name)
    # labwc, Wayfire and COSMIC have no include directive: hooks adds marked lines.
    if shutil.which("labwc"):
        system = Path("/etc/xdg/labwc/rc.xml")  # a user rc.xml replaces it, so start from its settings
        if not p["labwc"].exists() and system.is_file():
            p["labwc"].parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(system, p["labwc"])
        hooks.main(["add", "labwc", str(p["labwc"]), TAP])
        add_line(p["labwc_autostart"], "whirl &")
        done.append(_("%s: shortcuts added (%s applies them now)") % ("labwc", "labwc --reconfigure"))
    if shutil.which("wayfire"):
        hooks.main(["add", "wayfire", str(p["wayfire"]), TAP])
        done.append(_("%s: shortcuts added") % "Wayfire")
    if shutil.which("cosmic-comp"):
        hooks.main(["add", "cosmic", str(p["cosmic"]), TAP])
        done.append(_("%s: shortcuts added") % "COSMIC")
    if shutil.which("gnome-shell"):
        # A package ships the extension system-wide; install.sh copies it for the user.
        # GNOME prefers the user's copy, so one left by an earlier install.sh would hide the package's.
        shutil.rmtree(p["extension"], ignore_errors=True)
        if not (SYSTEM_EXTENSIONS / UUID).is_dir():
            p["extension"].mkdir(parents=True)
            for name in ("metadata.json", "extension.js"):
                shutil.copyfile(GNOME_SOURCE / name, p["extension"] / name)
        _gnome_enabled(True)
        done.append(_("GNOME: the Shift extension is installed; log out and back in once to turn it on"))
        if p["extension"].is_dir() and _gsettings("get", "org.gnome.shell", "disable-user-extensions") == "true":
            done.append(_("  Note: user extensions are turned off; turn them on in the Extensions app"))
    return done


def remove() -> None:
    p = _paths()
    for name in ("whirl-open", "whirl-tools", "whirl-actions"):  # the KWin shortcuts
        try:
            subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.kglobalaccel", "--object-path",
                            "/kglobalaccel", "--method", "org.kde.KGlobalAccel.unregister", "kwin", name],
                           capture_output=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass  # no gdbus or no KDE: nothing registered
    for key, (own, line) in _includes().items():
        remove_line(p[key], line)
        own.unlink(missing_ok=True)
    for key in ("labwc", "wayfire", "cosmic"):
        hooks.main(["remove", "-", str(p[key])])
    remove_line(p["labwc_autostart"], "whirl &")
    if p["labwc_autostart"].is_file() and not p["labwc_autostart"].read_text().strip():
        p["labwc_autostart"].unlink()
    if gnome_extension_installed():
        shutil.rmtree(p["extension"], ignore_errors=True)
        _gnome_enabled(False)
        # Hand "locate pointer" back to GNOME's defaults if the extension still holds it.
        if _gsettings("get", "org.gnome.mutter", "locate-pointer-key") == "'Shift_L'":
            _gsettings("reset", "org.gnome.mutter", "locate-pointer-key")
            _gsettings("reset", "org.gnome.desktop.interface", "locate-pointer")


if __name__ == "__main__":
    if sys.argv[1:] == ["add"]:
        print("\n".join(add()))
    elif sys.argv[1:] == ["remove"]:
        remove()
    else:
        sys.exit(__doc__)
