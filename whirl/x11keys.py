"""Lone Shift/Ctrl/Alt taps on X11 desktops other than KDE (XFCE, Cinnamon, MATE, ...).

X11 lets any client watch the keyboard with the RECORD extension and type with XTEST,
so no special permission is needed. Wayland allows neither; there only KWin can do this.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Callable

try:
    import Xlib.threaded  # noqa: F401  one Display is used from the listener and the GUI thread
    from Xlib import X, XK, display
    from Xlib.error import XError
    from Xlib.ext import record
    from Xlib.protocol import rq
except ImportError:  # python-xlib is optional
    display = None

MODES = {"Shift_L": "convert", "Shift_R": "convert", "Control_L": "tools", "Control_R": "tools",
         "Alt_L": "actions", "Alt_R": "actions"}
FILE_MANAGERS = re.compile(r"dolphin|nautilus|thunar|nemo|caja|pcmanfm|krusader|doublecmd|spacefm|peony"
                           r"|elementary\.files|dde-file-manager|konqueror|xfdesktop|whirl", re.I)


@dataclass
class Tap:
    mode: str
    window_class: str
    pid: int
    desktop: bool
    dragging: bool


def available() -> bool:
    if display is None:
        return False
    try:
        d = display.Display()
    except Exception:  # no X server reachable
        return False
    try:
        return d.has_extension("RECORD") and d.has_extension("XTEST")
    finally:
        d.close()


class Tracker:
    """Turns key and button events into lone-modifier taps: a modifier pressed with no
    other key down and released with nothing pressed in between (so Shift+A, Ctrl+C
    and Ctrl+click never count)."""

    def __init__(self):
        self.down: set[int] = set()
        self.buttons: set[int] = set()  # held pointer buttons, as seen since start
        self.pending: int | None = None

    def event(self, kind: str, code: int, keysym_name: str | None = None) -> str | None:
        if kind == "press":
            self.pending = code if keysym_name in MODES and not self.down else None
            self.down.add(code)
        elif kind == "release":
            self.down.discard(code)
            if code == self.pending:
                self.pending = None
                return MODES[keysym_name] if keysym_name in MODES else None
        elif kind == "button":
            self.buttons.add(code)
            self.pending = None
        elif kind == "button_up":
            self.buttons.discard(code)
        return None

    @property
    def dragging(self) -> bool:
        return bool(self.buttons & {1, 2, 3})


class Listener(threading.Thread):
    def __init__(self, on_tap: Callable[[Tap], None]):
        super().__init__(daemon=True)
        self.on_tap = on_tap
        self.local = display.Display()  # queries; the record connection blocks
        self.record = display.Display()
        self.tracker = Tracker()
        self.names = {XK.string_to_keysym(n): n for n in MODES}  # keysym_to_string is None for these
        self.ctx = self.record.record_create_context(0, [record.AllClients], [{
            "core_requests": (0, 0), "core_replies": (0, 0), "ext_requests": (0, 0, 0, 0),
            "ext_replies": (0, 0, 0, 0), "delivered_events": (0, 0), "errors": (0, 0),
            "client_started": False, "client_died": False,
            "device_events": (X.KeyPress, X.ButtonRelease)}])  # a range: key and button press/release

    def run(self):
        self.record.record_enable_context(self.ctx, self._reply)

    def _reply(self, reply):
        if reply.category != record.FromServer or reply.client_swapped or not reply.data:
            return
        data = reply.data
        while data:
            ev, data = rq.EventField(None).parse_binary_value(data, self.record.display, None, None)
            if ev.type in (X.ButtonPress, X.ButtonRelease):
                self.tracker.event("button" if ev.type == X.ButtonPress else "button_up", ev.detail)
                continue
            if ev.type not in (X.KeyPress, X.KeyRelease):
                continue
            name = self.names.get(self.local.keycode_to_keysym(ev.detail, 0))
            mode = self.tracker.event("press" if ev.type == X.KeyPress else "release", ev.detail, name)
            if mode:
                try:
                    self.on_tap(self._tap(mode))
                except XError:
                    pass  # the window went away mid-query

    def _tap(self, mode: str) -> Tap:
        d = self.local
        root = d.screen().root
        active = root.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
        cls, pid, desktop = "", 0, False
        if active and active.value[0]:
            w = d.create_resource_object("window", active.value[0])
            cls = " ".join(w.get_wm_class() or ())
            p = w.get_full_property(d.intern_atom("_NET_WM_PID"), X.AnyPropertyType)
            pid = int(p.value[0]) if p else 0
            t = w.get_full_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), X.AnyPropertyType)
            desktop = bool(t) and d.intern_atom("_NET_WM_WINDOW_TYPE_DESKTOP") in t.value
        # Not query_pointer(): X can report a button as held long after its release.
        return Tap(mode, cls, pid, desktop, self.tracker.dragging)

    def copy(self) -> None:
        """Ctrl+C into the focused window, as if typed."""
        from Xlib.ext import xtest
        d = self.local
        ctrl, c = d.keysym_to_keycode(XK.string_to_keysym("Control_L")), d.keysym_to_keycode(XK.string_to_keysym("c"))
        for kind, code in ((X.KeyPress, ctrl), (X.KeyPress, c), (X.KeyRelease, c), (X.KeyRelease, ctrl)):
            xtest.fake_input(d, kind, code)
        d.sync()
