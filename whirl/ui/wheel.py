"""The format wheel: painting, hit testing, mouse, keyboard and drag-and-drop."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeDatabase, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget

from whirl import formats, geometry
from whirl.registry import Target, targets_for

ACCENT = QColor("#14806F")  # sea green, chosen by the user
ACCENT_TEXT = QColor("#FFFFFF")
INNER, OUTER = 52.0, 156.0
MAX_SLICES = 8
DWELL_MS = 400  # resting a drag on "Diğer…" turns the page (a drop would end the drag)
_mime = QMimeDatabase()


def format_icon(fmt: str) -> QIcon:
    m = _mime.mimeTypeForName(formats.FORMATS[fmt].mime)
    return QIcon.fromTheme(m.iconName(), QIcon.fromTheme(m.genericIconName()))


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
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)
        self._dwell = QTimer(self)
        self._dwell.setSingleShot(True)
        self._dwell.setInterval(DWELL_MS)
        self._dwell.timeout.connect(self._turn_page)

    # ---- state -------------------------------------------------------------

    @property
    def slices(self) -> list[Target | None]:
        return self.pages[self.page] if self.pages else []

    def set_files(self, files: list[Path]) -> None:
        self.files = [Path(f) for f in files if Path(f).is_file()]
        found = [f for f in map(formats.detect, self.files) if f]
        targets = targets_for({f.id for f in found}) if found else []
        main = found[0].category if found else ""
        targets.sort(key=lambda t: formats.FORMATS[t.fmt].category != main)  # same kind first
        self.pages, self.page, self.hover = paginate(targets), 0, None
        if not self.files:
            self.title = "Dosya yok"
        elif not found:
            self.title = "Desteklenmeyen tür"
        elif not targets:
            self.title = "Ortak format yok"
        else:
            self.title = self.files[0].name if len(self.files) == 1 else f"{len(self.files)} dosya"
        self.update()

    def place(self, x: float, y: float) -> None:
        cx, cy = geometry.clamp(x, y, self.width(), self.height(), OUTER + 8)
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
        else:
            files, fmt = list(self.files), target.fmt
            QTimer.singleShot(0, lambda: self.chosen.emit(files, fmt))

    # ---- drag and drop -----------------------------------------------------

    @staticmethod
    def _dragged(e) -> list[Path]:
        urls = e.mimeData().urls() if e.mimeData().hasUrls() else []
        return [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]

    def dragEnterEvent(self, e):
        files = self._dragged(e)
        if not files:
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
            self.dismissed.emit()  # opened to wait for a drag, but the pointer moves freely
            return
        idx = self._hit(e.position())
        if idx != self.hover:
            self.hover = idx
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.activate(self._hit(e.position()))
        else:
            self.dismissed.emit()

    def keyPressEvent(self, e):
        n, key = len(self.slices), e.key()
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

    # ---- painting ----------------------------------------------------------

    def paintEvent(self, _):
        if not self.files:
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
            if i == self.hover:
                wedge = QPainterPath()
                wedge.arcMoveTo(outer, 90 - start)  # Qt arcs: counter-clockwise from 3 o'clock
                wedge.arcTo(outer, 90 - start, -sp)
                wedge.arcTo(inner, 90 - start - sp, sp)
                wedge.closeSubpath()
                fill = QColor(ACCENT) if t is None or t.ready else QColor(muted)
                if t is not None and not t.ready:
                    fill.setAlpha(80)
                p.setPen(Qt.NoPen)
                p.setBrush(fill)
                p.drawPath(wedge)
            if n > 1:
                (x1, y1), (x2, y2) = geometry.point_at(start, INNER), geometry.point_at(start, OUTER)
                p.setPen(QPen(line, 1))
                p.drawLine(QPointF(c.x() + x1, c.y() + y1), QPointF(c.x() + x2, c.y() + y2))

            mx, my = geometry.point_at(geometry.center_angle(i, n), (INNER + OUTER) / 2)
            mid = QPointF(c.x() + mx, c.y() + my)
            lit = i == self.hover and (t is None or t.ready)
            p.setPen(muted if t is not None and not t.ready else ACCENT_TEXT if lit else text)
            p.setFont(label_font)
            if t is None:
                p.drawText(QRectF(mid.x() - 40, mid.y() - 10, 80, 20), Qt.AlignCenter, "Diğer…")
                continue
            icon = format_icon(t.fmt)
            if not icon.isNull():
                icon.paint(p, QRectF(mid.x() - 14, mid.y() - 26, 28, 28).toRect(), Qt.AlignCenter,
                           QIcon.Normal if t.ready else QIcon.Disabled)
            p.drawText(QRectF(mid.x() - 40, mid.y() + 2, 80, 20), Qt.AlignCenter, formats.FORMATS[t.fmt].label)
            if not t.ready:
                p.setFont(small)
                p.drawText(QRectF(mid.x() - 46, mid.y() + 20, 92, 16), Qt.AlignCenter, f"{t.missing} gerekli")

        p.setPen(QPen(line, 1))
        p.setBrush(pal.color(QPalette.AlternateBase) if self.hover == geometry.HUB else pal.color(QPalette.Base))
        p.drawEllipse(inner.adjusted(4, 4, -4, -4))
        p.setFont(small)
        p.setPen(text)
        title = p.fontMetrics().elidedText(self.title, Qt.ElideMiddle, int(2 * INNER - 18))
        p.drawText(QRectF(c.x() - INNER, c.y() - 16, 2 * INNER, 16), Qt.AlignCenter, title)
        p.setPen(muted)
        hint = f"{self.page + 1}/{len(self.pages)}" if len(self.pages) > 1 else "Esc"
        p.drawText(QRectF(c.x() - INNER, c.y() + 1, 2 * INNER, 16), Qt.AlignCenter, hint)
