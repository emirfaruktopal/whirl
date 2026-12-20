"""Ctrl+C into the focused window of a Wayland session, as x11keys does with XTest, so
the selection of any file manager reaches the clipboard without the user copying it.

KWin offers org_kde_kwin_fake_input; Sway, Hyprland and the other wlroots-based
compositors offer zwp_virtual_keyboard_v1. Both are spoken here over the Wayland wire
protocol, which needs no library. GNOME offers neither: its extension presses the keys.
"""

from __future__ import annotations

import array
import os
import socket
import struct
import time

from whirl.i18n import _

CONTROL_L, C = 0xFFE3, 0x63  # keysyms
KEY_LEFTCTRL, KEY_C = 29, 46  # evdev codes, for fake_input before version 6
# Our own keymap, so the key means C whatever the user's layout is. Key 1 (xkb 9) is C,
# key 2 does nothing: GTK drops the first key after the seat switches keyboards.
KEYMAP = b"""xkb_keymap {
xkb_keycodes "whirl" { minimum = 8; maximum = 10; <K1> = 9; <K2> = 10; };
xkb_types "whirl" { include "complete" };
xkb_compatibility "whirl" { include "complete" };
xkb_symbols "whirl" { key <K1> { [ c ] }; key <K2> { [ VoidSymbol ] }; };
};
\0"""
VK_C, VK_NOTHING = 1, 2
CONTROL_MASK = 1 << 2  # Control is the third real modifier


class WaylandError(OSError):
    pass


def _uint(value: int) -> bytes:
    return struct.pack("=I", value)


def _string(text: str) -> bytes:
    data = text.encode() + b"\0"
    return _uint(len(data)) + data + b"\0" * (-len(data) % 4)


class _Connection:
    def __init__(self):
        name = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
        if name.startswith("/"):
            path = name
        else:
            runtime = os.environ.get("XDG_RUNTIME_DIR")
            if not runtime:
                raise WaylandError("XDG_RUNTIME_DIR is not set")
            path = os.path.join(runtime, name)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(2)
        self.sock.connect(path)
        self.last_id = 1  # wl_display
        self.buffer = b""

    def new_id(self) -> int:
        self.last_id += 1
        return self.last_id

    def send(self, obj: int, opcode: int, *args: bytes, fd: int | None = None) -> None:
        body = b"".join(args)
        message = struct.pack("=II", obj, (8 + len(body)) << 16 | opcode) + body
        if fd is None:
            self.sock.sendall(message)
        else:
            self.sock.sendmsg([message], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))])

    def roundtrip(self) -> list[tuple[int, int, bytes]]:
        """Events up to the reply of a wl_display.sync: the server has handled everything sent."""
        callback = self.new_id()
        self.send(1, 0, _uint(callback))
        events = []
        while True:
            while len(self.buffer) < 8 or len(self.buffer) < struct.unpack_from("=I", self.buffer, 4)[0] >> 16:
                data = self.sock.recv(4096)
                if not data:
                    raise WaylandError("Wayland connection closed")
                self.buffer += data
            obj, size_op = struct.unpack_from("=II", self.buffer)
            size, opcode = size_op >> 16, size_op & 0xFFFF
            body, self.buffer = self.buffer[8:size], self.buffer[size:]
            if obj == 1 and opcode == 0:  # wl_display.error: object, code, message
                raise WaylandError(body[16:].split(b"\0")[0].decode(errors="replace"))
            if obj == callback:
                return events
            events.append((obj, opcode, body))

    def close(self) -> None:
        self.sock.close()


def _globals(events: list, registry: int) -> dict[str, tuple[int, int]]:
    out = {}
    for obj, opcode, body in events:
        if obj == registry and opcode == 0:  # wl_registry.global: name, interface, version
            name, length = struct.unpack_from("=II", body)
            interface = body[8:8 + length - 1].decode()
            out[interface] = (name, struct.unpack_from("=I", body, 8 + length + (-length % 4))[0])
    return out


def _bind(conn: _Connection, registry: int, found: dict, interface: str, version: int) -> int:
    name, offered = found[interface]
    obj = conn.new_id()
    conn.send(registry, 0, _uint(name), _string(interface), _uint(min(version, offered)), _uint(obj))
    return obj


def copy() -> bool:
    """Press Ctrl+C in the focused window. False when the compositor offers no way to."""
    conn = _Connection()
    try:
        registry = conn.new_id()
        conn.send(1, 1, _uint(registry))  # wl_display.get_registry
        found = _globals(conn.roundtrip(), registry)
        fake = found.get("org_kde_kwin_fake_input")
        if fake and fake[1] >= 4:
            obj = _bind(conn, registry, found, "org_kde_kwin_fake_input", 6)
            conn.send(obj, 0, _string("Whirl"), _string(_("Read the selected files")))  # authenticate
            if fake[1] >= 6:  # keyboard_keysym: layout independent
                keys = [(12, CONTROL_L, 1), (12, C, 1), (12, C, 0), (12, CONTROL_L, 0)]
            else:
                keys = [(10, KEY_LEFTCTRL, 1), (10, KEY_C, 1), (10, KEY_C, 0), (10, KEY_LEFTCTRL, 0)]
            for opcode, key, state in keys:
                conn.send(obj, opcode, _uint(key), _uint(state))
        elif "zwp_virtual_keyboard_manager_v1" in found and "wl_seat" in found:
            seat = _bind(conn, registry, found, "wl_seat", 1)
            manager = _bind(conn, registry, found, "zwp_virtual_keyboard_manager_v1", 1)
            keyboard = conn.new_id()
            conn.send(manager, 0, _uint(seat), _uint(keyboard))  # create_virtual_keyboard
            fd = os.memfd_create("whirl-keymap")
            try:
                os.write(fd, KEYMAP)
                conn.send(keyboard, 0, _uint(1), _uint(len(KEYMAP)), fd=fd)  # keymap: xkb_v1
            finally:
                os.close(fd)
            ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
            conn.send(keyboard, 1, _uint(ms), _uint(VK_NOTHING), _uint(1))
            conn.send(keyboard, 1, _uint(ms), _uint(VK_NOTHING), _uint(0))
            conn.roundtrip()
            time.sleep(0.05)  # let the window take in the new keymap
            conn.send(keyboard, 2, _uint(CONTROL_MASK), _uint(0), _uint(0), _uint(0))
            conn.send(keyboard, 1, _uint(ms), _uint(VK_C), _uint(1))
            conn.send(keyboard, 1, _uint(ms), _uint(VK_C), _uint(0))
            conn.send(keyboard, 2, _uint(0), _uint(0), _uint(0), _uint(0))
            conn.send(keyboard, 3)  # destroy
        else:
            return False
        conn.roundtrip()
        return True
    finally:
        conn.close()


def _array(body: bytes, offset: int = 0) -> list[int]:
    length = struct.unpack_from("=I", body, offset)[0]
    return list(struct.unpack_from(f"={length // 4}I", body, offset + 4))


def _str(body: bytes, offset: int = 0) -> str:
    length = struct.unpack_from("=I", body, offset)[0]
    return body[offset + 4:offset + 4 + length - 1].decode(errors="replace")


ACTIVATED = 2  # in the state arrays of both toplevel protocols


def focused_app_id() -> str | None:
    """app_id of the focused window, for compositors without their own IPC: labwc,
    Wayfire, river and niri offer wlr-foreign-toplevel-management, COSMIC its own
    toplevel-info on top of ext-foreign-toplevel-list. None when neither is offered."""
    conn = _Connection()
    try:
        registry = conn.new_id()
        conn.send(1, 1, _uint(registry))
        found = _globals(conn.roundtrip(), registry)
        if "zwlr_foreign_toplevel_manager_v1" in found:
            manager = _bind(conn, registry, found, "zwlr_foreign_toplevel_manager_v1", 3)
            app_ids, active = {}, set()
            for obj, opcode, body in conn.roundtrip() + conn.roundtrip():
                if obj != manager and opcode == 1:  # handle.app_id
                    app_ids[obj] = _str(body)
                elif obj != manager and opcode == 4:  # handle.state
                    if ACTIVATED in _array(body):
                        active.add(obj)
                    else:
                        active.discard(obj)
            return next((app_ids[h] for h in active if h in app_ids), "")
        cosmic = found.get("zcosmic_toplevel_info_v1")
        if cosmic and cosmic[1] >= 2 and "ext_foreign_toplevel_list_v1" in found:
            info = _bind(conn, registry, found, "zcosmic_toplevel_info_v1", 3)
            listing = _bind(conn, registry, found, "ext_foreign_toplevel_list_v1", 1)
            app_ids, cosmic_of, active = {}, {}, None
            for obj, opcode, body in conn.roundtrip():
                if obj == listing and opcode == 0:  # list.toplevel: a new ext handle
                    handle, cosmic_handle = struct.unpack_from("=I", body)[0], conn.new_id()
                    cosmic_of[cosmic_handle] = handle
                    conn.send(info, 1, _uint(cosmic_handle), _uint(handle))  # get_cosmic_toplevel
                elif obj != listing and opcode == 3:  # ext handle.app_id
                    app_ids[obj] = _str(body)
            # cosmic-comp sends the states on its next refresh, not in reply to the request.
            waiting = set(cosmic_of)
            for _ in range(10):
                for obj, opcode, body in conn.roundtrip():
                    if obj in cosmic_of and opcode == 8:  # cosmic handle.state
                        waiting.discard(obj)
                        if ACTIVATED in _array(body):
                            active = cosmic_of[obj]
                if not waiting:
                    break
                time.sleep(0.05)
            return app_ids.get(active, "")
        return None
    finally:
        conn.close()
