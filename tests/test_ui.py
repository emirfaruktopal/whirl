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


def test_video_wheel_pages(qapp, video):
    w, got, _ = make([video])
    assert len(w.pages) == 2 and w.slices[-1] is None
    assert [t.fmt for t in w.slices[:4]] == ["mkv", "mov", "webm", "avi"]
    click(w, slice_pos(w, None))
    assert w.page == 1 and got == []


def test_unknown_file(qapp, tmp_path):
    f = tmp_path / "x.zzz"
    f.write_bytes(b"?")
    w, _, _ = make([f])
    assert w.slices == [] and w.title == "Desteklenmeyen tür"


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
