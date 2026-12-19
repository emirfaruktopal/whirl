"""Shelf: a small window above the others that holds files until they are dragged on."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileInfo, QMimeData, QSize, Qt, QUrl
from PySide6.QtWidgets import QFileIconProvider, QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from whirl.i18n import _

TITLE = "Whirl shelf"  # not translated: the KWin script keeps the window with this caption above others


class _List(QListWidget):
    def __init__(self):
        super().__init__()
        self.setViewMode(QListWidget.IconMode)
        self.setIconSize(QSize(48, 48))
        self.setGridSize(QSize(96, 84))
        self.setWordWrap(True)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDefaultDropAction(Qt.CopyAction)

    def mimeData(self, items):
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(i.data(Qt.UserRole)) for i in items])
        return data

    def supportedDropActions(self):
        return Qt.CopyAction  # dragging out never moves (deletes) the file

    def startDrag(self, actions):
        super().startDrag(Qt.CopyAction)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        if e.source() is self:
            return e.ignore()
        self.window().add([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])
        e.setDropAction(Qt.CopyAction)
        e.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            for item in self.selectedItems():
                self.takeItem(self.row(item))
            self.window().refresh()
        else:
            super().keyPressEvent(e)


class Shelf(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setWindowTitle(TITLE)
        self.resize(340, 200)
        self.list = _List()
        self.hint = QLabel(_("Drag the files from here to wherever you like. Delete: remove from the shelf."))
        self.hint.setWordWrap(True)
        self.hint.setEnabled(False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self.list)
        lay.addWidget(self.hint)
        self._icons = QFileIconProvider()

    def files(self) -> list[str]:
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def add(self, paths: list[Path]) -> None:
        have = set(self.files())
        for p in paths:
            if p.exists() and str(p) not in have:
                item = QListWidgetItem(self._icons.icon(QFileInfo(str(p))), p.name)
                item.setData(Qt.UserRole, str(p))
                item.setToolTip(str(p))
                self.list.addItem(item)
                have.add(str(p))
        self.refresh()
        self.show()
        self.raise_()

    def refresh(self) -> None:
        if not self.list.count():
            self.hide()

    def closeEvent(self, e):
        self.list.clear()  # closing the shelf empties it; the files stay where they are
        super().closeEvent(e)
