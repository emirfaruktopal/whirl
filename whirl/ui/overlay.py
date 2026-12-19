"""Transparent full-screen window that hosts the wheel.

A Wayland app cannot put a window at a given position, but KWin tells us the cursor
position on the active screen; a full-screen transparent window on that screen lets
the wheel be painted exactly there.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QVBoxLayout, QWidget

from whirl import compositor
from whirl.ui.wheel import Wheel

TITLE = "Whirl wheel"  # the KWin script gives focus to the window with this caption
DRAG_WAIT_MS = 600  # opened with no files: how long to wait for a drag to enter


class Overlay(QWidget):
    chosen = Signal(list, str)
    blocked = Signal(str, str)
    closed = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(TITLE)
        self.wheel = Wheel(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.wheel)
        self.wheel.chosen.connect(self._chosen)
        self.wheel.blocked.connect(self.blocked)
        self.wheel.dismissed.connect(self.close_wheel)
        self._pos: tuple[float, float] | None = None
        self._wait = QTimer(self)
        self._wait.setSingleShot(True)
        self._wait.setInterval(DRAG_WAIT_MS)
        self._wait.timeout.connect(lambda: self.wheel.files or self.close_wheel())

    def show_wheel(self, files: list[Path], x: float | None = None, y: float | None = None,
                   screen_name: str = "", mode: str = "convert", prompt: bool = False) -> None:
        """With no files the window waits for a drop: invisibly for a moment (a drag may be
        under way), or, with prompt, as an empty wheel until a drop, a click or Esc."""
        screens = QGuiApplication.screens()
        screen = next((s for s in screens if s.name() == screen_name), None) or QGuiApplication.primaryScreen()
        self.wheel.prompt = prompt
        self.wheel.set_files(files, mode)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        g = screen.geometry()
        self._pos = (g.width() / 2, g.height() / 2) if x is None else (x, y)
        # COSMIC draws nothing behind a full-screen window: the file manager to drag from would vanish.
        self.showMaximized() if compositor.cosmic() else self.showFullScreen()
        self.wheel.place(*self._pos)
        self.activateWindow()
        self.wheel.setFocus()
        if not self.wheel.files and not prompt:
            self._wait.start()

    def resizeEvent(self, e):
        # Full-screen size arrives after show(); re-clamp the wheel to the real size.
        if self._pos:
            self.wheel.resize(self.size())
            self.wheel.place(*self._pos)

    def close_wheel(self) -> None:
        self._wait.stop()
        was_visible = self.isVisible()
        self.hide()
        self._pos = None
        if was_visible:
            self.closed.emit()

    def finish(self, ok: bool) -> None:
        """Show the result in the wheel for a moment, then close it."""
        if self.isVisible() and self.wheel.busy is not None:
            self.wheel.finish(ok)
            QTimer.singleShot(600 if ok else 1500, self.close_wheel)

    def _chosen(self, files, fmt) -> None:
        if fmt.startswith("act:"):
            self.close_wheel()
        self.chosen.emit(files, fmt)  # conversions and tools: the wheel stays open with the progress
