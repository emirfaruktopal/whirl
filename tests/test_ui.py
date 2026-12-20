import time

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from whirl import geometry
from whirl.ui.wheel import INNER, OUTER, Wheel


def pump(ms=50):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()


def make(files):
    w = Wheel()
    w.resize(1000, 800)
    w.set_files(files)
    w.place(500, 400)
    got, gone = [], []
    w.chosen.connect(lambda f, fmt: got.append((f, fmt)))
    w.dismissed.connect(lambda: gone.append(1))
    return w, got, gone


def slice_pos(w, fmt):
    i = [t.fmt if t else None for t in w.slices].index(fmt)
    x, y = geometry.point_at(geometry.center_angle(i, len(w.slices)), (INNER + OUTER) / 2)
    return w.center + QPointF(x, y)


def click(w, pos):
    for t in (QEvent.MouseMove, QEvent.MouseButtonPress):
        btn = Qt.LeftButton if t == QEvent.MouseButtonPress else Qt.NoButton
        QApplication.sendEvent(w, QMouseEvent(t, pos, pos, btn, btn, Qt.NoModifier))
    pump()


def key(w, k):
    QApplication.sendEvent(w, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier))
    pump()


def test_png_wheel_offers_image_formats(qapp, png):
    w, _, _ = make([png])
    fmts = [t.fmt for t in w.slices if t]
    assert {"jpg", "webp", "avif", "tiff"} <= set(fmts) and "png" not in fmts and "mp3" not in fmts


def test_click_slice_chooses(qapp, png):
    w, got, _ = make([png])
    click(w, slice_pos(w, "webp"))
    assert got == [([png], "webp")]


def test_click_hub_or_outside_dismisses_without_converting(qapp, png):
    for pos in (QPointF(500, 400), QPointF(500 + OUTER + 30, 400)):
        w, got, gone = make([png])
        click(w, pos)
        assert got == [] and gone


def test_keyboard(qapp, png):
    w, got, gone = make([png])
    key(w, Qt.Key_Right)
    key(w, Qt.Key_Right)
    assert w.hover == 1
    key(w, Qt.Key_Return)
    assert got == [([png], w.slices[1].fmt)]
    key(w, Qt.Key_Escape)
    assert gone
    w2, got2, _ = make([png])
    key(w2, Qt.Key_1)
    assert got2 == [([png], w2.slices[0].fmt)]


def test_video_wheel(qapp, video):
    w, _, _ = make([video])
    assert len(w.pages) == 1
    assert [t.fmt for t in w.slices] == ["mkv", "mov", "webm", "avi", "wmv", "gif", "mp3"]


def test_image_wheel_pages(qapp, png):
    w, got, _ = make([png])
    assert len(w.pages) == 2 and w.slices[-1] is None
    assert [t.fmt for t in w.slices[:4]] == ["jpg", "webp", "avif", "tiff"]
    click(w, slice_pos(w, None))
    assert w.page == 1 and got == []


def test_unknown_file(qapp, tmp_path):
    f = tmp_path / "x.zzz"
    f.write_bytes(b"?")
    w, _, _ = make([f])
    assert w.slices == [] and w.title == "Unsupported type"


def test_queue_keeps_going_after_a_failure(qapp, png, tmp_path):
    from whirl.ui.jobs import JobQueue
    bad = tmp_path / "bozuk.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\nxx")
    q, batches = JobQueue(3), []
    q.batch_done.connect(batches.append)
    q.submit([png, bad, tmp_path / "yok.png"], "webp")
    end = time.monotonic() + 20
    while not batches and time.monotonic() < end:
        pump()
    q.shutdown()
    assert {r.src.name: r.status for r in batches[0]} == {"foto.png": "ok", "bozuk.png": "failed", "yok.png": "failed"}


# ---- drag and drop ---------------------------------------------------------

from PySide6.QtCore import QMimeData, QPoint, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent  # noqa: E402


def mime(*paths):
    m = QMimeData()
    m.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return m


def drag(w, cls, pos, data):
    # Shift held, as when the wheel was opened by a Shift tap: the source offers Move.
    ev = cls(QPoint(int(pos.x()), int(pos.y())), Qt.CopyAction | Qt.MoveAction, data, Qt.LeftButton, Qt.ShiftModifier)
    QApplication.sendEvent(w, ev)
    return ev


def drop(w, pos, data):
    ev = QDropEvent(pos, Qt.CopyAction | Qt.MoveAction, data, Qt.LeftButton, Qt.ShiftModifier)
    QApplication.sendEvent(w, ev)
    pump()
    return ev


def test_drop_on_slice_converts_dragged_files_as_copy(qapp, png):
    w, got, _ = make([])  # opened with no selection, waiting for the drag
    data = mime(png)
    assert drag(w, QDragEnterEvent, QPointF(500, 400), data).isAccepted()
    assert w.files == [png]
    pos = slice_pos(w, "webp")
    assert drag(w, QDragMoveEvent, pos, data).dropAction() == Qt.CopyAction
    ev = drop(w, pos, data)
    assert ev.isAccepted() and ev.dropAction() == Qt.CopyAction  # never Move: Dolphin keeps the original
    assert got == [([png], "webp")]


def test_dragged_files_replace_the_selection(qapp, png, tmp_path):
    other = tmp_path / "baska.png"
    other.write_bytes(png.read_bytes())
    w, got, _ = make([png])
    data = mime(other)
    drag(w, QDragEnterEvent, w.center, data)
    drop(w, slice_pos(w, "jpg"), data)
    assert got == [([other], "jpg")]


def test_drop_on_hub_or_outside_does_nothing(qapp, png):
    for where in (QPointF(500, 400), QPointF(500 + OUTER + 30, 400)):
        w, got, gone = make([png])
        data = mime(png)
        drag(w, QDragEnterEvent, w.center, data)
        ev = drop(w, where, data)
        assert not ev.isAccepted() and got == [] and gone


def test_text_drag_is_ignored(qapp):
    w, _, _ = make([])
    data = QMimeData()
    data.setText("yazi")
    assert not drag(w, QDragEnterEvent, QPointF(500, 400), data).isAccepted()


def test_resting_drag_on_more_turns_page(qapp, png):
    w, got, _ = make([])
    data = mime(png)
    drag(w, QDragEnterEvent, QPointF(500, 400), data)
    drag(w, QDragMoveEvent, slice_pos(w, None), data)
    pump(600)
    assert w.page == 1 and got == []


def test_overlay_waits_for_drag_then_closes(qapp):
    from whirl.ui.overlay import DRAG_WAIT_MS, Overlay
    o = Overlay()
    o.show_wheel([], 300, 300)
    assert o.isVisible()
    pump(DRAG_WAIT_MS + 200)
    assert not o.isVisible()


# ---- progress in the wheel -------------------------------------------------

def test_drop_keeps_wheel_open_and_fills_the_slice(qapp, png):
    w, got, gone = make([])
    data = mime(png)
    drag(w, QDragEnterEvent, QPointF(500, 400), data)
    pos = slice_pos(w, "webp")
    drop(w, pos, data)
    idx = [t and t.fmt for t in w.slices].index("webp")
    assert got == [([png], "webp")] and w.busy == idx and not gone
    w.set_progress(0.5)
    pump(400)
    assert abs(w.fill - 0.5) < 0.01  # eases to the reported value, never past it
    w.set_progress(0.3)
    assert w._fill_to == 0.5  # progress never goes backwards
    w.finish(True)
    pump(400)
    assert w.fill == 1.0 and w.outcome == "ok"


def test_busy_wheel_ignores_slices_and_escape_backgrounds(qapp, png):
    w, got, gone = make([png])
    click(w, slice_pos(w, "jpg"))
    assert len(got) == 1
    click(w, slice_pos(w, "webp"))  # a click while busy only hides the wheel
    assert len(got) == 1 and gone
    w2, got2, gone2 = make([png])
    key(w2, Qt.Key_1)
    key(w2, Qt.Key_2)
    assert len(got2) == 1 and not gone2
    key(w2, Qt.Key_Escape)
    assert gone2


def test_overlay_closes_after_finish(qapp, png):
    from whirl.ui.overlay import Overlay
    o = Overlay()
    closed = []
    o.closed.connect(lambda: closed.append(1))
    o.show_wheel([png], 300, 300)
    o.wheel.activate(0)
    pump()
    assert o.isVisible()
    o.finish(True)
    pump(900)
    assert not o.isVisible() and closed


# ---- Ctrl and Alt wheels ---------------------------------------------------

def test_modes_switch_and_bar_click(qapp, png):
    w, got, _ = make([png])
    w.set_mode("tools")
    assert w.mode == "tools" and {t.fmt for t in w.slices} >= {"tool:compress", "tool:half"}
    w.set_mode("actions")
    assert [t.fmt for t in w.slices][:2] == ["act:send", "act:shelf"]
    w.grab()  # paints the mode bar and records where each mode sits
    rect = next(r for r, m in w._mode_rects if m == "convert")
    click(w, rect.center())
    assert w.mode == "convert" and got == []


def test_action_does_not_fill_the_wheel(qapp, png):
    w, got, gone = make([png])
    w.set_mode("actions")
    click(w, slice_pos(w, "act:path"))
    assert got == [([png], "act:path")] and w.busy is None


def test_prompt_wheel_waits_for_a_drop(qapp, png):
    from whirl.ui.overlay import DRAG_WAIT_MS, Overlay
    o = Overlay()
    o.show_wheel([], 300, 300, prompt=True)
    pump(DRAG_WAIT_MS + 200)
    assert o.isVisible() and o.wheel.title == "Drop here"  # stays until a drop or Esc
    QApplication.sendEvent(o.wheel, QMouseEvent(QEvent.MouseMove, QPointF(5, 5), QPointF(5, 5),
                                                Qt.NoButton, Qt.NoButton, Qt.NoModifier))
    assert o.isVisible()  # moving the pointer toward the file manager must not close it
    data = mime(png)
    drag(o.wheel, QDragEnterEvent, o.wheel.center, data)
    assert o.wheel.files == [png]


def test_bar_hides_keys_without_kwin(qapp, png):
    w, _, _ = make([png])
    w.keys = False
    w.grab()
    assert len(w._mode_rects) == 3


def test_open_wheel_catches_lone_ctrl_and_alt_on_gnome(qapp, png):
    def tap(w, k, mods=Qt.NoModifier, between=None):
        QApplication.sendEvent(w, QKeyEvent(QEvent.KeyPress, k, mods))
        if between:
            key(w, between)
        QApplication.sendEvent(w, QKeyEvent(QEvent.KeyRelease, k, Qt.NoModifier))

    w, _, gone = make([png])
    tap(w, Qt.Key_Control)
    assert w.mode == "convert"  # elsewhere the desktop catches the keys
    w.own_keys = True
    tap(w, Qt.Key_Control, Qt.ControlModifier, between=Qt.Key_A)  # Ctrl+A is no tap
    assert w.mode == "convert"
    tap(w, Qt.Key_Control)
    assert w.mode == "tools"
    tap(w, Qt.Key_Alt)
    assert w.mode == "actions" and not gone
    tap(w, Qt.Key_Alt)
    assert gone


def _bare_whirl():
    from PySide6.QtCore import QObject
    from whirl.app import Whirl

    w = Whirl.__new__(Whirl)
    QObject.__init__(w)
    w._reading = False
    w.shown = []
    w.overlay = type("Overlay", (), {"show_wheel": lambda _self, *a, **kw: w.shown.append((a, kw))})()
    return w


def test_x11_copy_resets_reading_on_error_and_ignores_double_finish(qapp, monkeypatch):
    from PySide6.QtGui import QGuiApplication
    from whirl import app as app_mod

    w = _bare_whirl()

    def boom():
        raise RuntimeError("xtest failed")

    monkeypatch.setattr(app_mod.x11keys, "copy", boom)
    w._x11_copy("convert")
    assert w._reading is False and len(w.shown) == 1

    w.shown.clear()

    def change_then_boom():
        QGuiApplication.clipboard().setText("picked")
        raise RuntimeError("xtest failed after change")

    monkeypatch.setattr(app_mod.x11keys, "copy", change_then_boom)
    try:
        w._x11_copy("convert")
        assert w._reading is False and len(w.shown) == 1
    finally:
        QGuiApplication.clipboard().clear()


def test_act_terminal_ignores_missing_terminal(qapp, monkeypatch, tmp_path):
    from whirl import app as app_mod

    w = _bare_whirl()
    launched = []
    monkeypatch.setattr(app_mod, "terminal", lambda folder: None)
    monkeypatch.setattr(app_mod.subprocess, "Popen", lambda *a, **kw: launched.append((a, kw)))
    w.act("act:terminal", [tmp_path / "a.png"])
    assert launched == []


def test_send_handles_kdeconnect_oserror_and_timeout(qapp, monkeypatch, tmp_path):
    import subprocess
    from types import SimpleNamespace
    from whirl import app as app_mod

    w = _bare_whirl()

    class SyncThread:
        def __init__(self, target, daemon=True):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(app_mod.threading, "Thread", SyncThread)
    for err in (OSError("kdeconnect missing"), subprocess.TimeoutExpired(["kdeconnect-cli"], 60)):
        notes = []

        def fake_run(argv, **kw):
            if "-a" in argv:
                return SimpleNamespace(stdout="dev1 Phone\n", returncode=0)
            raise err

        monkeypatch.setattr(app_mod.subprocess, "run", fake_run)
        monkeypatch.setattr(app_mod.notify, "notify", lambda title, body, **kw: notes.append((title, body, kw)))
        w.send([tmp_path / "a.png"])
        assert len(notes) == 1
        assert notes[0][0] == "Could not send"
        assert "a.png" in notes[0][1]
        assert notes[0][2]["icon"] == "dialog-error"
