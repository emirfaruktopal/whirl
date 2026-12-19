"""Job queue (thread pool around convert.convert) and the progress window."""

from __future__ import annotations

import itertools
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget

from whirl import convert
from whirl.i18n import _
from whirl.tools import TOOLS

SHOW_AFTER_MS = 700  # quick conversions finish before the window would flash up


class JobQueue(QObject):
    added = Signal(int, str, str)  # job id, file name, format
    progress = Signal(int, float)
    done = Signal(int, object)  # job id, convert.Result
    batch_done = Signal(list)  # [convert.Result]

    def __init__(self, workers: int = max(1, (os.cpu_count() or 2) // 2)):
        super().__init__()
        self._pool = ThreadPoolExecutor(workers, thread_name_prefix="whirl-job")
        self._ids = itertools.count(1)
        self._cancel: dict[int, threading.Event] = {}

    def submit(self, files: list[Path], fmt: str) -> list[int]:
        """One job per file; a group tool (merge, zip) is one job for all of them."""
        ids = []
        results: list[convert.Result] = []
        lock = threading.Lock()
        group = fmt in TOOLS and TOOLS[fmt].group
        jobs = [[Path(f) for f in files]] if group else [Path(f) for f in files]
        for f in jobs:
            job, ev = next(self._ids), threading.Event()
            ids.append(job)
            self._cancel[job] = ev
            name = f[0].name + (f" +{len(f) - 1}" if len(f) > 1 else "") if group else f.name
            self.added.emit(job, name, TOOLS[fmt].label if fmt in TOOLS else fmt.upper())

            def run(f=f, job=job, ev=ev):
                try:  # one broken file must never stop the others
                    r = convert.convert(f, fmt, ev, lambda x: self.progress.emit(job, x))
                except Exception as exc:  # noqa: BLE001
                    r = convert.Result(f[0] if group else f, fmt, "failed", message=_("Unexpected error: {error}").format(error=exc))
                self._cancel.pop(job, None)
                self.done.emit(job, r)
                with lock:
                    results.append(r)
                    if len(results) == len(jobs):
                        self.batch_done.emit(list(results))

            self._pool.submit(run)
        return ids

    def cancel(self, job: int) -> None:
        if ev := self._cancel.get(job):
            ev.set()

    def cancel_all(self) -> None:
        for ev in list(self._cancel.values()):
            ev.set()

    def shutdown(self) -> None:
        self.cancel_all()
        self._pool.shutdown(wait=True, cancel_futures=True)


class ProgressWindow(QWidget):
    def __init__(self, queue: JobQueue):
        super().__init__(None, Qt.Window)
        self.setWindowTitle(_("Whirl — Conversions"))
        self.queue, self.rows, self.running = queue, {}, 0
        self.hold = lambda: False  # True while the wheel itself shows the progress
        body = QWidget()
        self.list = QVBoxLayout(body)
        self.list.addStretch()
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(body)
        stop = QPushButton(_("Cancel all"))
        stop.clicked.connect(queue.cancel_all)
        lay = QVBoxLayout(self)
        lay.addWidget(scroll)
        lay.addWidget(stop, alignment=Qt.AlignRight)
        self.resize(560, 240)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SHOW_AFTER_MS)
        self._timer.timeout.connect(self.reveal)
        queue.added.connect(self._added)
        queue.progress.connect(self._progress)
        queue.done.connect(self._done)

    def _added(self, job, name, fmt):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 2, 0, 2)
        row.bar = QProgressBar(textVisible=False, maximumWidth=150)
        row.bar.setRange(0, 0)  # busy until the engine reports progress
        row.status = QLabel()
        row.stop = QPushButton(_("Cancel"))
        row.stop.clicked.connect(lambda: self.queue.cancel(job))
        h.addWidget(QLabel(f"{name}  →  {fmt}"), 1)
        for w in (row.bar, row.status, row.stop):
            h.addWidget(w)
        self.rows[job] = row
        self.list.insertWidget(self.list.count() - 1, row)
        self.running += 1
        if not self.isVisible():
            self._timer.start()

    def reveal(self):
        if self.running and not self.hold():
            self.show()

    def _progress(self, job, frac):
        if row := self.rows.get(job):
            row.bar.setRange(0, 1000)
            row.bar.setValue(int(frac * 1000))

    def _done(self, job, r):
        self.running -= 1
        if row := self.rows.get(job):
            row.bar.setRange(0, 1000)
            row.bar.setValue(1000 if r.status == "ok" else 0)
            row.status.setText({"ok": _("Done"), "skipped": _("Skipped"), "cancelled": _("Cancelled")}.get(r.status, _("Error")))
            row.status.setToolTip(r.message)
            row.stop.setEnabled(False)
        if not self.running:
            QTimer.singleShot(2500, self._clear)

    def _clear(self):
        if self.running:
            return
        for row in self.rows.values():
            row.deleteLater()
        self.rows.clear()
        self.hide()
