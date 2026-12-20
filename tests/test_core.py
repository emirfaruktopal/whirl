import math
from pathlib import Path

from whirl import formats, geometry as g
from whirl.engines.base import Engine
from whirl.registry import targets_for
from whirl.selection import parse_uri_list


def test_wheel_slices_clockwise_from_top():
    assert [g.slice_at(x, y, 4, 50, 150) for x, y in [(0, -100), (100, 0), (0, 100), (-100, 0)]] == [0, 1, 2, 3]
    assert g.slice_at(5, 5, 4, 50, 150) == g.HUB
    assert g.slice_at(300, 0, 4, 50, 150) is None


def test_every_angle_hits_the_nearest_slice():
    for n in range(1, 9):
        for deg in range(0, 360, 3):
            i = g.slice_at(*g.point_at(deg, 100), n, 50, 150)
            assert abs((deg - g.center_angle(i, n) + 180) % 360 - 180) <= g.span(n) / 2 + 1e-6


def test_clamp_keeps_wheel_on_screen():
    assert g.clamp(5, 5, 1920, 1080, 160) == (160, 160)
    assert g.clamp(1919, 1079, 1920, 1080, 160) == (1760, 920)


def test_detect_trusts_content_over_extension(png, tmp_path):
    fake = tmp_path / "aslinda.jpg"
    fake.write_bytes(png.read_bytes())
    assert formats.detect(fake).id == "png"
    unknown = tmp_path / "x.zzz"
    unknown.write_bytes(b"hello")
    assert formats.detect(unknown) is None


class Fake(Engine):
    def __init__(self, conv, ok, package="pkg"):
        self.conversions, self.ok, self.package, self.name = conv, ok, package, package

    def available(self):
        return self.ok


def test_targets_for_mixed_selection_and_missing_tools():
    e = [Fake({"png": frozenset({"jpg", "webp"}), "jpg": frozenset({"png", "webp"})}, True)]
    assert [t.fmt for t in targets_for({"png"}, e)] == ["jpg", "webp"]
    assert [t.fmt for t in targets_for({"png", "jpg"}, e)] == ["png", "jpg", "webp"]
    [t] = targets_for({"mp4"}, [Fake({"mp4": frozenset({"webm"})}, False, "ffmpeg")])
    assert not t.ready and t.missing == "ffmpeg"


def test_parse_uri_list():
    data = b"# comment\r\nfile:///home/u/iki%20kelime.png\r\nfile://localhost/tmp/%C3%A7.jpg\r\nhttps://x.org/a.png\r\n"
    assert [str(p) for p in parse_uri_list(data)] == ["/home/u/iki kelime.png", "/tmp/ç.jpg"]


def test_distro_names_and_hints():
    from whirl import distro
    assert distro.family('ID=ubuntu\nID_LIKE=debian') == "debian"
    assert distro.family('ID="fedora"') == "fedora"
    assert distro.family('ID=cachyos\nID_LIKE=arch') == "arch"
    assert distro.packages("libreoffice-fresh, pandoc-cli", "debian") == "libreoffice pandoc"
    assert distro.install_hint("poppler", "suse") == "sudo zypper install poppler-tools"
    assert distro.install_hint("ffmpeg", "arch") == "sudo pacman -S --needed ffmpeg"
    assert distro.packages("pyside6", "debian") == "python3-pyside6.qtwidgets python3-pyside6.qtdbus"
    assert distro.packages("pyside6 python-xlib", "suse").startswith("python3")
    assert "{py}" not in distro.packages("pyside6 python-xlib", "suse")


def test_terminal_prefers_TERMINAL(monkeypatch, tmp_path):
    from whirl import tools
    term = tmp_path / "kitty"
    term.write_text("#!/bin/sh\n")
    term.chmod(0o755)
    monkeypatch.setenv("TERMINAL", str(term))
    assert tools.terminal(tmp_path) == [str(term), "--directory", str(tmp_path)]
    monkeypatch.setenv("TERMINAL", "")
    monkeypatch.setenv("PATH", str(tmp_path))
    term.rename(tmp_path / "xterm")
    assert tools.terminal(tmp_path) == ["xterm"]  # no flag: started with cwd=folder


def test_clipboard_files_from_any_file_manager(monkeypatch, tmp_path):
    from whirl import selection
    f = tmp_path / "a b.png"
    f.write_bytes(b"x")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setattr(selection.shutil, "which", lambda b: "/usr/bin/" + b)
    monkeypatch.setattr(selection, "clipboard_types", lambda: ["x-special/gnome-copied-files", "text/plain"])
    monkeypatch.setattr(selection, "_paste", lambda mime: f"copy\n{f.as_uri()}\nfile:///yok/b.png".encode())
    assert selection.clipboard_files() == [f]  # missing files dropped, "copy" line skipped
    monkeypatch.setattr(selection, "clipboard_types", lambda: ["text/plain"])
    assert selection.clipboard_files() == []


def test_x11_lone_modifier_taps():
    from whirl.x11keys import Tracker
    t = Tracker()
    assert t.event("press", 50, "Shift_L") is None and t.event("release", 50, "Shift_L") == "convert"
    t.event("press", 50, "Shift_L"); t.event("press", 38, None); t.event("release", 38, None)
    assert t.event("release", 50, "Shift_L") is None  # Shift+A
    t.event("press", 37, "Control_L"); t.event("button", 1); t.event("button_up", 1)
    assert t.event("release", 37, "Control_L") is None  # Ctrl+click
    t.event("press", 37, "Control_L"); t.event("press", 50, "Shift_L"); t.event("release", 50, "Shift_L")
    assert t.event("release", 37, "Control_L") is None  # two modifiers together
    t.event("button", 1)  # a drag: the tap still counts, and is marked as dragging
    t.event("press", 64, "Alt_L")
    assert t.event("release", 64, "Alt_L") == "actions" and t.dragging
    t.event("button_up", 1)
    assert not t.dragging


def test_compositor_active_window(monkeypatch, tmp_path):
    from whirl import compositor
    answers = {
        "activewindow": {"class": "thunar", "pid": 42},
        "cursorpos": {"x": 2100, "y": 300},
        "get_tree": {"nodes": [{"nodes": [{"focused": False, "app_id": "foot"},
                                          {"focused": True, "app_id": None, "pid": 7,
                                           "window_properties": {"class": "Nemo"}}]}]},
    }
    monkeypatch.setattr(compositor, "_json", lambda argv: answers[next(a for a in argv if a in answers)])
    monkeypatch.delenv("SWAYSOCK", raising=False)
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "x")
    assert compositor.active_window() == compositor.Window("thunar", 42, 2100, 300)
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE")
    monkeypatch.setenv("SWAYSOCK", "/run/sway.sock")
    assert compositor.active_window() == compositor.Window("Nemo", 7)  # no cursor: screen centre

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "sway")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "sway").mkdir()
    (tmp_path / "sway" / "config").write_text("set $mod Mod4\n")
    assert not compositor.hooked()
    (tmp_path / "sway" / "config").write_text(f"include {tmp_path}/sway/whirl.conf\n")
    assert compositor.hooked()
    monkeypatch.delenv("SWAYSOCK")
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "x")
    (tmp_path / "hypr").mkdir()
    (tmp_path / "hypr" / "hyprland.lua").write_text(f'pcall(dofile, "{tmp_path}/hypr/whirl.lua")\n')
    assert compositor.hooked()


def test_wayland_ctrl_c_through_fake_input(monkeypatch, tmp_path):
    """wayland speaks the Wayland wire protocol; a fake KWin checks what it sends."""
    import socket
    import struct
    import threading

    from whirl import wayland

    path = tmp_path / "wayland-test"
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    server.listen(1)
    requests = []

    def serve():
        conn, _ = server.accept()
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                return
            data += chunk
            while len(data) >= 8 and len(data) >= struct.unpack_from("=I", data, 4)[0] >> 16:
                obj, size_op = struct.unpack_from("=II", data)
                body, data = data[8:size_op >> 16], data[size_op >> 16:]
                requests.append((obj, size_op & 0xFFFF, body))
                if (obj, size_op & 0xFFFF) == (1, 0):  # wl_display.sync: announce, then done
                    callback = struct.unpack_from("=I", body)[0]
                    if callback == 3:
                        name = wayland._string("org_kde_kwin_fake_input")
                        event = struct.pack("=I", 7) + name + struct.pack("=I", 6)
                        conn.sendall(struct.pack("=II", 2, (8 + len(event)) << 16) + event)
                    conn.sendall(struct.pack("=III", callback, 12 << 16, 0))

    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setenv("WAYLAND_DISPLAY", str(path))
    assert wayland.copy() is True
    bind = next(r for r in requests if r[:2] == (2, 0))
    assert struct.unpack_from("=I", bind[2])[0] == 7 and b"org_kde_kwin_fake_input" in bind[2]
    fake = struct.unpack_from("=I", bind[2], len(bind[2]) - 4)[0]
    keys = [struct.unpack("=II", body) for obj, op, body in requests if obj == fake and op == 12]
    assert keys == [(wayland.CONTROL_L, 1), (wayland.C, 1), (wayland.C, 0), (wayland.CONTROL_L, 0)]


def test_compositor_hooks_add_and_remove_only_their_lines(tmp_path):
    from whirl import hooks
    tap = "gdbus call --dest org.whirl.Whirl"
    rc = '<?xml version="1.0"?>\n<labwc_config>\n  <keyboard>\n    <keybind key="W-q"/>\n  </keyboard>\n</labwc_config>\n'
    added = hooks.labwc(rc, tap)
    assert added.count('onRelease="yes"') == 3 and "<default />" not in added
    assert hooks.remove(added) == rc
    fresh = hooks.labwc("", tap)  # a new keyboard section keeps labwc's own keybinds
    assert "<default />" in fresh and fresh.index("<keyboard>") < fresh.index("Shift_L")
    bare = rc.replace('    <keybind key="W-q"/>\n', '    <repeatRate>25</repeatRate>\n')
    assert "<default />" in hooks.labwc(bare, tap) and hooks.remove(hooks.labwc(bare, tap)) == bare

    ini = "[core]\nplugins = command\n\n[command]\nbinding_term = <super> KEY_ENTER\n"
    added = hooks.wayfire(ini, tap)
    assert "binding_whirl_tools = <ctrl>" in added and "[autostart]\nwhirl = whirl" in added
    assert hooks.remove(added) == ini

    ron = "{\n    (modifiers: [Super], key: \"t\"): Spawn(\"foot\"),\n}\n"
    added = hooks.cosmic(ron, tap)
    assert added.count("Spawn(") == 4 and "(modifiers: [Alt]): Spawn(" in added
    assert hooks.remove(added) == ron

    conf = tmp_path / "cosmic" / "custom"
    hooks.main(["add", "cosmic", str(conf), tap])
    hooks.main(["add", "cosmic", str(conf), tap])  # reinstalling does not duplicate
    assert conf.read_text().count("org.whirl.Whirl") == 3
    hooks.main(["remove", "-", str(conf)])
    assert "whirl" not in conf.read_text()


def test_language_follows_the_locale_variables():
    from whirl import i18n
    assert i18n.languages({"LANG": "pt_BR.UTF-8"}) == ["pt_BR", "pt"]
    assert i18n.languages({"LANG": "de_DE.UTF-8", "LANGUAGE": "fr:en"})[:2] == ["fr", "en"]
    assert i18n.languages({"LC_ALL": "C", "LANGUAGE": "fr"}) == ["C"]  # gettext ignores LANGUAGE under C
    assert i18n.load(["pt_BR", "pt"])[0] == "pt" and i18n.load(["zh_HK", "zh"])[0] == "zh_HK"
    assert i18n.load(["xx", "en", "tr"]) == ("en", {})  # English is a choice, not a miss
    code, tr = i18n.load(["tr_TR", "tr"])
    assert code == "tr" and tr["Convert"] == "Dönüştür"


def test_catalogs_cover_every_text_with_the_same_placeholders():
    import ast
    import json
    import re
    root = Path(__file__).parent.parent
    keys = set()
    for f in set((root / "whirl").rglob("*.py")) - {root / "whirl" / "i18n.py"}:
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_" and node.args:
                assert isinstance(node.args[0], ast.Constant), f"{f}: _() needs a literal text"
                keys.add(node.args[0].value)
    keys |= set(re.findall(r'\bsay "([^"]+)"', (root / "install.sh").read_text()))
    marks = lambda text: sorted(re.findall(r"\{\w*\}|%s", text))  # noqa: E731
    catalogs = sorted((root / "whirl" / "locale").glob("*.json"))
    assert len(catalogs) >= 20
    for path in catalogs:
        catalog = json.loads(path.read_text(encoding="utf-8"))
        assert set(catalog) == keys, (path.name, keys ^ set(catalog))
        for key, text in catalog.items():
            assert text and marks(text) == marks(key), (path.name, key, text)


def test_language_choice_and_names(tmp_path):
    from whirl import i18n
    conf = tmp_path / "whirl.conf"
    assert i18n.chosen(conf) == ""
    conf.write_text("[General]\ntheme=dark\nlanguage=de\n")
    assert i18n.chosen(conf) == "de"
    catalogs = {p.stem for p in i18n.LOCALE.glob("*.json")}
    assert set(i18n.NAMES) == catalogs | {"en"}  # every language the panel offers has a catalog


def test_start_at_login_writes_or_hides_the_entry(tmp_path):
    from whirl.ui import settings
    entry = tmp_path / "autostart" / "whirl.desktop"
    settings.set_start_at_login(False, entry)
    assert not settings.starts_at_login(entry) and "Hidden=true" in entry.read_text()
    settings.set_start_at_login(True, entry)
    assert settings.starts_at_login(entry) and entry.read_text().startswith("[Desktop Entry]")


def test_a_system_wide_autostart_entry_counts_until_the_user_turns_it_off(tmp_path):
    from whirl.ui import settings
    entry, system = tmp_path / "user" / "whirl.desktop", tmp_path / "whirl.desktop"
    system.write_text(settings.ENTRY)
    assert settings.starts_at_login(entry, system)
    settings.set_start_at_login(False, entry)
    assert not settings.starts_at_login(entry, system)


def test_user_setup_adds_and_removes_only_its_own_lines(tmp_path, monkeypatch):
    from whirl import usersetup
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(usersetup.shutil, "which", lambda name: None)  # no labwc, Wayfire, COSMIC or GNOME here
    monkeypatch.setattr(usersetup.subprocess, "run", lambda *a, **k: None)  # nor the KDE shortcut service
    monkeypatch.setattr(usersetup, "SYSTEM_EXTENSIONS", tmp_path / "none")
    sway, hypr = tmp_path / "sway" / "config", tmp_path / "hypr" / "hyprland.lua"
    for f, text in ((sway, "bindsym Mod4+Return exec foot"), (hypr, "hl.exec_cmd('waybar')\n")):
        f.parent.mkdir()
        f.write_text(text)
    assert len(usersetup.add()) == 2
    usersetup.add()  # again, as at the next update: no second include
    assert sway.read_text().count("whirl.conf") == 1 and "Shift_L" in (tmp_path / "sway" / "whirl.conf").read_text()
    usersetup.remove()
    assert sway.read_text() == "bindsym Mod4+Return exec foot\n" and hypr.read_text() == "hl.exec_cmd('waybar')\n"
    assert not (tmp_path / "sway" / "whirl.conf").exists() and not (tmp_path / "hypr" / "whirl.lua").exists()


def test_package_extension_replaces_a_user_copy(tmp_path, monkeypatch):
    from whirl import usersetup
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(usersetup.shutil, "which", lambda name: "/usr/bin/gnome-shell" if name == "gnome-shell" else None)
    monkeypatch.setattr(usersetup, "_gsettings", lambda *a: None)
    monkeypatch.setattr(usersetup.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(usersetup, "SYSTEM_EXTENSIONS", tmp_path / "system")
    user = tmp_path / "data" / "gnome-shell" / "extensions" / usersetup.UUID
    usersetup.add()  # install.sh, no package: a copy for the user
    assert (user / "extension.js").is_file()
    (tmp_path / "system" / usersetup.UUID).mkdir(parents=True)
    usersetup.add()  # the package's first start: GNOME would load the old user copy over it
    assert not user.exists()


def test_labwc_hook_handles_single_line_and_unclosed_keyboard():
    from whirl import hooks
    tap = "gdbus call --dest org.whirl.Whirl"

    single = "<labwc_config><keyboard></keyboard></labwc_config>"
    added = hooks.labwc(single, tap)
    assert added.count("<keyboard") == 1 and added.count('onRelease="yes"') == 3
    assert "<default />" in added and "<keyboard>\n" in added and "\n    <keybind " in added
    removed = hooks.remove(added)
    assert hooks.MARK not in removed and removed.replace("\n", "") == single

    with_default = "<keyboard><default /></keyboard>"
    added2 = hooks.labwc(with_default, tap)
    assert added2.count("<keyboard") == 1 and added2.count("<default />") == 1
    assert added2.count('onRelease="yes"') == 3 and "<keyboard>\n" in added2
    assert hooks.remove(added2) == "<keyboard>\n<default /></keyboard>"

    unclosed = "<labwc_config>\n  <keyboard>\n    <repeatRate>25</repeatRate>"
    added3 = hooks.labwc(unclosed, tap)
    assert added3.count("<keyboard") == 1 and added3.count('onRelease="yes"') == 3
    assert "<default />" in added3
    assert hooks.remove(added3) == unclosed

    unclosed_inline = "<keyboard><default />"
    added4 = hooks.labwc(unclosed_inline, tap)
    assert added4.count("<keyboard") == 1 and added4.count("<default />") == 1
    assert added4.count('onRelease="yes"') == 3
    assert hooks.remove(added4) == "<keyboard>\n<default />"


def test_gnome_enabled_ignores_malformed_gsettings(monkeypatch):
    from whirl import usersetup
    for raw in ("not-a-list", "'single-string'"):
        calls = []
        monkeypatch.setattr(usersetup, "_gsettings", lambda *a, r=raw: (calls.append(a), r)[1])
        usersetup._gnome_enabled(True)
        assert all(c[0] != "set" for c in calls)


def test_wayland_missing_xdg_runtime_dir(monkeypatch):
    import pytest
    from whirl import wayland
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    with pytest.raises(wayland.WaylandError):
        wayland._Connection()


def test_wayland_focused_app_id_drops_deactivated_toplevel(monkeypatch, tmp_path):
    import socket
    import struct
    import threading

    from whirl import wayland

    path = tmp_path / "wayland-focus"
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    server.listen(1)

    def send_ev(conn, obj, op, payload=b""):
        conn.sendall(struct.pack("=II", obj, (8 + len(payload)) << 16 | op) + payload)

    def pack_array(items):
        raw = struct.pack(f"={len(items)}I", *items)
        return struct.pack("=I", len(raw)) + raw

    def serve():
        conn, _ = server.accept()
        data = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                return
            data += chunk
            while len(data) >= 8 and len(data) >= struct.unpack_from("=I", data, 4)[0] >> 16:
                obj, size_op = struct.unpack_from("=II", data)
                body, data = data[8:size_op >> 16], data[size_op >> 16:]
                if (obj, size_op & 0xFFFF) == (1, 0):
                    callback = struct.unpack_from("=I", body)[0]
                    if callback == 3:
                        event = struct.pack("=I", 5) + wayland._string("zwlr_foreign_toplevel_manager_v1") + struct.pack("=I", 3)
                        send_ev(conn, 2, 0, event)
                    elif callback == 5:
                        send_ev(conn, 10, 1, wayland._string("org.gnome.Nautilus"))
                        send_ev(conn, 10, 4, pack_array([wayland.ACTIVATED]))
                    elif callback == 6:
                        send_ev(conn, 10, 4, pack_array([]))
                    send_ev(conn, callback, 0, struct.pack("=I", 0))

    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setenv("WAYLAND_DISPLAY", str(path))
    try:
        assert wayland.focused_app_id() == ""
    finally:
        server.close()


def test_selection_missing_tool_errors_are_localized(monkeypatch):
    import pytest
    from whirl import i18n, selection

    monkeypatch.setattr(selection.shutil, "which", lambda name: None)
    with pytest.raises(selection.SelectionError) as exc_gdbus:
        selection.dolphin_selection(123)
    assert str(exc_gdbus.value) == "'gdbus' is needed (glib2 package)"

    with pytest.raises(selection.SelectionError) as exc_wl:
        selection.copied_files(lambda: True)
    assert str(exc_wl.value) == "'wl-paste' is needed (wl-clipboard package)"

    _, tr = i18n.load(["tr"])
    assert tr["'{tool}' is needed ({package} package)"].format(tool="gdbus", package="glib2") == "'gdbus' gerekli (glib2 paketi)"
