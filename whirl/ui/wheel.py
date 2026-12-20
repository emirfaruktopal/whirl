"""The format wheel: painting, hit testing, mouse, keyboard and drag-and-drop."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeDatabase, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget

from whirl import distro, formats, geometry, tools
from whirl.i18n import _
from whirl.registry import Target, targets_for

ACCENT = QColor("#14806F")  # sea green, chosen by the user
ACCENT_TEXT = QColor("#FFFFFF")
INNER, OUTER = 52.0, 156.0
MAX_SLICES = 8
# Wheel, the key that opens it, and its name; the bar above the wheel shows all three.
MODES = [("convert", "Shift", _("Convert")), ("tools", "Ctrl", _("Tools")), ("actions", "Alt", _("Actions"))]
OWN_KEYS = {Qt.Key_Control: "tools", Qt.Key_Alt: "actions"}
DWELL_MS = 400  # resting a drag on "More…" turns the page (a drop would end the drag)
_mime = QMimeDatabase()


def format_icon(fmt: str) -> QIcon:
    m = _mime.mimeTypeForName(formats.FORMATS[fmt].mime)
    return QIcon.fromTheme(m.iconName(), QIcon.fromTheme(m.genericIconName()))


def slice_icon(t: Target) -> QIcon:
    return QIcon.fromTheme(t.icon) if t.icon else format_icon(t.fmt)


def slice_label(t: Target) -> str:
    return t.label or formats.FORMATS[t.fmt].label


def paginate(targets: list[Target]) -> list[list[Target | None]]:
    """Pages of at most MAX_SLICES; None is the 'more' slice that turns the page."""
    if len(targets) <= MAX_SLICES:
        return [list(targets)]
    per = MAX_SLICES - 1
    return [targets[i:i + per] + [None] for i in range(0, len(targets), per)]


class Wheel(QWidget):
    chosen = Signal(list, str)  # files, target format id
    blocked = Signal(str, str)  # target format id, missing package
    dismissed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.files: list[Path] = []
        self.pages: list[list[Target | None]] = []
        self.page = 0
        self.hover: int | None = None
        self.center = QPointF(0, 0)
        self.title = ""
        self.mode = "convert"
        self.prompt = False  # no files yet: show an empty wheel that asks for a drop
        self.keys = True  # the bar names Shift/Ctrl/Alt only where those keys open the wheels
        # GNOME lets the extension catch lone Shift only: the open wheel catches Ctrl and Alt.
        self.own_keys = False
        self._lone: int | None = None  # a modifier held with no other key or click since
        self._mode_rects: list[tuple[QRectF, str]] = []
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)
        self._dwell = QTimer(self)
        self._dwell.setSingleShot(True)
        self._dwell.setInterval(DWELL_MS)
        self._dwell.timeout.connect(self._turn_page)
        # Progress of the chosen conversion: the dropped-on slice fills from the hub out.
        self.busy: int | None = None
        self.fill = 0.0  # shown
        self._fill_to = 0.0  # reported; the shown value eases toward it
        self.outcome = ""  # "", "ok" or "failed"
        self._ease = QTimer(self)
        self._ease.setInterval(16)
        self._ease.timeout.connect(self._step_fill)

    # ---- state -------------------------------------------------------------

    @property
    def slices(self) -> list[Target | None]:
        return self.pages[self.page] if self.pages else []

    def set_files(self, files: list[Path], mode: str | None = None) -> None:
        self.mode = mode or self.mode
        self.files = [Path(f) for f in files if Path(f).is_file()]
        found = [f for f in map(formats.detect, self.files) if f]
        if self.mode == "actions":
            targets, found = tools.actions_for(len(self.files)), found or self.files  # any file will do
        elif self.mode == "tools":
            targets = tools.tools_for([f.id for f in found]) if len(found) == len(self.files) else []
        else:
            targets = targets_for({f.id for f in found}) if found else []
            main = found[0].category if found else ""
            targets.sort(key=lambda t: formats.FORMATS[t.fmt].category != main)  # same kind first
        self.pages, self.page, self.hover = paginate(targets), 0, None
        self.busy, self.fill, self._fill_to, self.outcome = None, 0.0, 0.0, ""
        if not self.files:
            self.title = _("Drop here") if self.prompt else _("No files")
        elif not found:
            self.title = _("Unsupported type")
        elif not targets:
            self.title = _("No tools") if self.mode == "tools" else _("No common format")
        else:
            self.title = self.files[0].name if len(self.files) == 1 else _("{count} files").format(count=len(self.files))
        self.update()

    def set_mode(self, mode: str) -> None:
        if self.busy is None and mode != self.mode:
            self.set_files(self.files, mode)

    def place(self, x: float, y: float) -> None:
        cx, cy = geometry.clamp(x, y, self.width(), self.height(), OUTER + 44)  # room for the mode bar
        self.center = QPointF(cx, cy)
        self.update()

    def _hit(self, pos: QPointF) -> int | None:
        d = pos - self.center
        return geometry.slice_at(d.x(), d.y(), len(self.slices), INNER, OUTER)

    def _turn_page(self) -> None:
        self.page = (self.page + 1) % len(self.pages)
        self.hover = None
        self.update()

    def activate(self, idx: int | None) -> None:
        if idx is None or idx == geometry.HUB or not self.slices:
            self.dismissed.emit()
            return
        target = self.slices[idx]
        if target is None:
            self._turn_page()
        elif not target.ready:
            self.blocked.emit(target.fmt, target.missing)
        elif target.fmt.startswith("act:"):  # actions finish at once or open their own window
            files, act = list(self.files), target.fmt
            QTimer.singleShot(0, lambda: self.chosen.emit(files, act))
        else:
            self.busy, self.hover, self.fill, self._fill_to = idx, idx, 0.0, 0.0
            self.update()
            files, fmt = list(self.files), target.fmt
            QTimer.singleShot(0, lambda: self.chosen.emit(files, fmt))

    def set_progress(self, frac: float) -> None:
        self._fill_to = max(self._fill_to, min(1.0, frac))
        self._ease.start()

    def finish(self, ok: bool) -> None:
        self.outcome = "ok" if ok else "failed"
        self.set_progress(1.0 if ok else self._fill_to)
        self.update()

    def _step_fill(self) -> None:
        # Easing only smooths real progress reports; it never runs ahead of them.
        self.fill += (self._fill_to - self.fill) * 0.25
        if abs(self._fill_to - self.fill) < 0.002:
            self.fill = self._fill_to
            self._ease.stop()
        self.update()

    # ---- drag and drop -----------------------------------------------------

    @staticmethod
    def _dragged(e) -> list[Path]:
        urls = e.mimeData().urls() if e.mimeData().hasUrls() else []
        return [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]

    def dragEnterEvent(self, e):
        files = self._dragged(e)
        if not files or self.busy is not None:
            e.ignore()
            return
        if not self.files:  # opened before we knew what is being dragged
            self.place(e.position().x(), e.position().y())
        if files != self.files:
            self.set_files(files)
        self.dragMoveEvent(e)

    def dragMoveEvent(self, e):
        idx = self._hit(e.position())
        if idx != self.hover:
            self.hover = idx
            more = idx is not None and idx >= 0 and self.slices[idx] is None
            self._dwell.start() if more else self._dwell.stop()
            self.update()
        # Always Copy: the user tapped Shift, and Shift+drop means "move" to Dolphin,
        # which would delete the original.
        e.setDropAction(Qt.CopyAction)
        e.accept()

    def dropEvent(self, e):
        self._dwell.stop()
        idx = self._hit(e.position())
        target = self.slices[idx] if idx is not None and idx >= 0 else None
        if target is None or not target.ready:
            e.ignore()  # the drag ends with nothing done; the source keeps its file
        else:
            e.setDropAction(Qt.CopyAction)
            e.accept()
        # Act after the drop returns so the source's drag loop ends first.
        QTimer.singleShot(0, lambda: self.activate(idx))

    # ---- input -------------------------------------------------------------

    def mouseMoveEvent(self, e):
        if not self.files:
            if not self.prompt:
                self.dismissed.emit()  # opened to wait for a drag, but the pointer moves freely
            return
        if self.busy is not None:
            return
        idx = self._hit(e.position())
        if idx != self.hover:
            self.hover = idx
            self.update()

    def mousePressEvent(self, e):
        self._lone = None
        if self.busy is not None:
            self.dismissed.emit()  # hide the wheel; the conversion goes on in the background
        elif e.button() == Qt.LeftButton:
            mode = next((m for r, m in self._mode_rects if r.contains(e.position())), None)
            self.set_mode(mode) if mode else self.activate(self._hit(e.position()))
        else:
            self.dismissed.emit()

    def keyPressEvent(self, e):
        n, key = len(self.slices), e.key()
        self._lone = key if key in OWN_KEYS and not e.isAutoRepeat() else None
        if self.busy is not None:
            if key == Qt.Key_Escape:
                self.dismissed.emit()
            return
        if key == Qt.Key_Escape:
            self.dismissed.emit()
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.activate(self.hover if self.hover is not None and self.hover >= 0 else None)
        elif n and key in (Qt.Key_Right, Qt.Key_Down, Qt.Key_Tab, Qt.Key_Left, Qt.Key_Up, Qt.Key_Backtab):
            step = 1 if key in (Qt.Key_Right, Qt.Key_Down, Qt.Key_Tab) else -1
            start = self.hover if self.hover is not None and self.hover >= 0 else (-1 if step > 0 else 0)
            self.hover = (start + step) % n
            self.update()
        elif n and Qt.Key_1 <= key <= Qt.Key_9 and key - Qt.Key_1 < n:
            self.activate(key - Qt.Key_1)
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        mode = OWN_KEYS.get(e.key()) if self.own_keys and e.key() == self._lone else None
        self._lone = None
        if mode == self.mode:
            self.dismissed.emit()  # the same key again closes the wheel, as the other keys do
        elif mode:
            self.set_mode(mode)
        else:
            super().keyReleaseEvent(e)

    # ---- painting ----------------------------------------------------------

    def _wedge(self, start: float, sweep: float, r_in: float, r_out: float) -> QPainterPath:
        c = self.center
        out = QRectF(c.x() - r_out, c.y() - r_out, 2 * r_out, 2 * r_out)
        inn = QRectF(c.x() - r_in, c.y() - r_in, 2 * r_in, 2 * r_in)
        path = QPainterPath()
        path.arcMoveTo(out, 90 - start)  # Qt arcs: counter-clockwise from 3 o'clock
        path.arcTo(out, 90 - start, -sweep)
        path.arcTo(inn, 90 - start - sweep, sweep)
        path.closeSubpath()
        return path

    def _paint_modes(self, p: QPainter, surface: QColor, text: QColor, muted: QColor, line: QColor) -> None:
        """Bar above the wheel: which key opens which wheel; the current one is lit."""
        font = QFont(self.font())
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        p.setFont(font)
        fm = p.fontMetrics()
        parts = [(m, f"{key}  {name}" if self.keys else name) for m, key, name in MODES]
        widths = [fm.horizontalAdvance(t) + 20 for _, t in parts]
        x = self.center.x() - (sum(widths) + 4 * (len(parts) - 1)) / 2
        y = self.center.y() - OUTER - 36
        bar = QRectF(x - 4, y - 4, sum(widths) + 4 * (len(parts) - 1) + 8, 30)
        p.setPen(QPen(line, 1))
        p.setBrush(surface)
        p.drawRoundedRect(bar, 15, 15)
        self._mode_rects = []
        for (mode, label), w in zip(parts, widths):
            r = QRectF(x, y, w, 22)
            if mode == self.mode:
                p.setPen(Qt.NoPen)
                p.setBrush(ACCENT)
                p.drawRoundedRect(r, 11, 11)
            p.setPen(ACCENT_TEXT if mode == self.mode else muted if self.busy is not None else text)
            p.drawText(r, Qt.AlignCenter, label)
            self._mode_rects.append((r, mode))
            x += w + 4

    def paintEvent(self, event):
        if not self.files and not self.prompt:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        surface = pal.color(QPalette.Window)
        surface.setAlpha(245)
        text = pal.color(QPalette.WindowText)
        line = pal.color(QPalette.Mid)
        muted = pal.color(QPalette.PlaceholderText)
        c, n = self.center, len(self.slices)
        outer = QRectF(c.x() - OUTER, c.y() - OUTER, 2 * OUTER, 2 * OUTER)
        inner = QRectF(c.x() - INNER, c.y() - INNER, 2 * INNER, 2 * INNER)
        self._paint_modes(p, surface, text, muted, line)

        ring = QPainterPath()
        ring.addEllipse(outer)
        ring.addEllipse(inner)
        p.setPen(QPen(line, 1))
        p.setBrush(surface)
        p.drawPath(ring)

        label_font = QFont(self.font())
        label_font.setWeight(QFont.DemiBold)
        small = QFont(self.font())
        small.setPointSizeF(max(7.0, small.pointSizeF() - 1.5))
        sp = geometry.span(n) if n else 0

        for i, t in enumerate(self.slices):
            start = geometry.center_angle(i, n) - sp / 2
            p.setPen(Qt.NoPen)
            if i == self.busy:
                track = QColor(ACCENT)
                track.setAlpha(70)
                p.setBrush(track)
                p.drawPath(self._wedge(start, sp, INNER, OUTER))
                p.setBrush(QColor("#B3261E") if self.outcome == "failed" else ACCENT)
                p.drawPath(self._wedge(start, sp, INNER, INNER + (OUTER - INNER) * self.fill))
            elif i == self.hover and self.busy is None:
                fill = QColor(ACCENT) if t is None or t.ready else QColor(muted)
                if t is not None and not t.ready:
                    fill.setAlpha(80)
                p.setBrush(fill)
                p.drawPath(self._wedge(start, sp, INNER, OUTER))
            if n > 1:
                (x1, y1), (x2, y2) = geometry.point_at(start, INNER), geometry.point_at(start, OUTER)
                p.setPen(QPen(line, 1))
                p.drawLine(QPointF(c.x() + x1, c.y() + y1), QPointF(c.x() + x2, c.y() + y2))

            mx, my = geometry.point_at(geometry.center_angle(i, n), (INNER + OUTER) / 2)
            mid = QPointF(c.x() + mx, c.y() + my)
            lit = (i == self.busy and self.fill > 0.5) or (
                i == self.hover and self.busy is None and (t is None or t.ready))
            p.setPen(muted if t is not None and not t.ready else ACCENT_TEXT if lit else text)
            p.setFont(label_font)
            if t is None:
                p.drawText(QRectF(mid.x() - 40, mid.y() - 10, 80, 20), Qt.AlignCenter, _("More…"))
                continue
            icon = slice_icon(t)
            if not icon.isNull():
                icon.paint(p, QRectF(mid.x() - 14, mid.y() - 26, 28, 28).toRect(), Qt.AlignCenter,
                           QIcon.Normal if t.ready else QIcon.Disabled)
            p.drawText(QRectF(mid.x() - 46, mid.y() + 2, 92, 34), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       slice_label(t))

        p.setPen(QPen(line, 1))
        p.setBrush(pal.color(QPalette.AlternateBase) if self.hover == geometry.HUB else pal.color(QPalette.Base))
        p.drawEllipse(inner)  # full size: a smaller hub leaves a see-through gap
        if self.busy is not None:
            big = QFont(label_font)
            big.setPointSizeF(big.pointSizeF() + 4)
            p.setFont(big)
            p.setPen(text)
            status = {"ok": "✓", "failed": _("Error")}.get(self.outcome, _("{percent}%").format(percent=int(self.fill * 100)))
            p.drawText(QRectF(c.x() - INNER, c.y() - 20, 2 * INNER, 24), Qt.AlignCenter, status)
            p.setFont(small)
            p.setPen(muted)
            hint = {"ok": _("Done"), "failed": _("See the notification")}.get(self.outcome, _("Esc: background"))
            p.drawText(QRectF(c.x() - INNER, c.y() + 5, 2 * INNER, 16), Qt.AlignCenter, hint)
            return
        p.setFont(small)
        hovered = self.slices[self.hover] if self.hover is not None and 0 <= self.hover < len(self.slices) else None
        if hovered is not None and not hovered.ready:  # the slice itself has no room to say what it lacks
            p.setPen(muted)
            need = _("Needs {packages}").format(packages=distro.packages(hovered.missing))
            p.drawText(QRectF(c.x() - INNER + 8, c.y() - 18, 2 * INNER - 16, 36),
                       Qt.AlignCenter | Qt.TextWordWrap, need)
            return
        p.setPen(text)
        title = p.fontMetrics().elidedText(self.title, Qt.ElideMiddle, int(2 * INNER - 18))
        p.drawText(QRectF(c.x() - INNER, c.y() - 16, 2 * INNER, 16), Qt.AlignCenter, title)
        p.setPen(muted)
        hint = f"{self.page + 1}/{len(self.pages)}" if len(self.pages) > 1 else "Esc"
        p.drawText(QRectF(c.x() - INNER, c.y() + 1, 2 * INNER, 16), Qt.AlignCenter, hint)
