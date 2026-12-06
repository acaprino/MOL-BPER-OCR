"""Live, read-only view of screenshot work across capture sessions."""

from __future__ import annotations

from collections import Counter

from PyQt6 import QtCore, QtGui, QtWidgets

from local_extraction_client import LocalExtractionClient
from work_queue import RECENT_LIMIT, QueueRow, QueueSnapshot


_STATES = {
    "queued": "In coda",
    "preparing": "Apertura cattura",
    "reading": "In lettura",
    "retrying": "Secondo tentativo",
    "saving": "Salvataggio",
    "waiting": "In attesa delle precedenti",
    "failed_waiting": "Lettura fallita · in attesa delle precedenti",
    "done": "Elaborata",
    "ignored": "Ignorata · schermata non BPER",
    "browsing": "Navigazione · nessuna pratica individuata",
    "incomplete": "Lettura incompleta · da riacquisire",
    "unassigned": "Letta · pratica da associare",
    "conflict": "Esclusa · pratica diversa allo scatto",
    "uncertain": "Elaborata · identificazione incerta",
    "failed": "Lettura fallita",
    "timed_out": "Tempo di lettura scaduto",
    "replaced": "Lettura sostituita da una nuova acquisizione",
    "storage_error": "Archivio non disponibile",
}
_NEXT_ACTIONS = {
    "unassigned": "Mostra la testata PEF del fascicolo per associare la lettura.",
    "conflict": "Verifica numero pratica e NDG sulla stessa testata PEF. Riapri la pratica corretta e riacquisisci la vista.",
    "uncertain": "Verifica numero pratica e NDG sulla testata PEF prima di esportare.",
    "failed": "Riapri la schermata in PEF e riacquisiscila.",
    "timed_out": "Riapri la schermata in PEF e riacquisiscila.",
    "incomplete": "Mostra i campi della vista e acquisiscila di nuovo.",
    "storage_error": "Ripristina l’accesso all’archivio prima di riprendere la cattura.",
}


class _QueueModel(QtCore.QAbstractTableModel):
    headers = ("Sessione", "Cattura", "Schermata", "Stato", "Pratica")

    def __init__(self, parent: QtCore.QObject) -> None:
        super().__init__(parent)
        self.rows: tuple[QueueRow, ...] = ()

    def replace(self, rows: tuple[QueueRow, ...]) -> None:
        if len(rows) == len(self.rows) and all(
            (old.session, old.sequence) == (new.session, new.sequence) for old, new in zip(self.rows, rows)
        ):
            old_rows, self.rows = self.rows, rows
            for index, (old, new) in enumerate(zip(old_rows, rows)):
                if old is not new:
                    cell = self.index(index, 2)
                    self.dataChanged.emit(cell, self.index(index, 4), [QtCore.Qt.ItemDataRole.DisplayRole])
            return
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: QtCore.QModelIndex = QtCore.QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section: int, orientation: QtCore.Qt.Orientation, role: int = 0) -> str | None:
        if role == QtCore.Qt.ItemDataRole.DisplayRole and orientation == QtCore.Qt.Orientation.Horizontal:
            return self.headers[section]
        return None

    def data(self, index: QtCore.QModelIndex, role: int = 0) -> str | None:
        if not index.isValid() or role != QtCore.Qt.ItemDataRole.DisplayRole:
            return None
        row = self.rows[index.row()]
        practice = row.practice or (f"Da verificare · contesto {row.context + 1}" if row.context is not None else "—")
        status = "Letta · da riacquisire" if row.state == "unassigned" and not row.attachable else _STATES[row.state]
        return (row.session, str(row.sequence + 1), row.page, status, practice)[index.column()]


class QueueTab(QtWidgets.QWidget):
    def __init__(self, client: LocalExtractionClient, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent)
        self._client = client
        self._snapshot: QueueSnapshot | None = None
        self._model = _QueueModel(self)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        title = QtWidgets.QLabel("Coda di elaborazione", self)
        title.setObjectName("cardTitle")
        layout.addWidget(title)
        self.summary = QtWidgets.QLabel(self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.table = QtWidgets.QTableView(self)
        self.table.setAccessibleName("Coda di elaborazione di tutte le sessioni")
        self.table.setModel(self._model)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.resizeSection(0, 165)
        header.resizeSection(1, 70)
        header.resizeSection(4, 155)
        for column in (2, 3):
            header.setSectionResizeMode(column, QtWidgets.QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        self.caption = QtWidgets.QLabel(self)
        layout.addWidget(self.caption)
        self.next_action = QtWidgets.QLabel(self)
        self.next_action.setWordWrap(True)
        self.next_action.hide()
        layout.addWidget(self.next_action)
        self.table.selectionModel().currentRowChanged.connect(self._show_next_action)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._refresh)

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        self._refresh()
        self._timer.start()

    def hideEvent(self, event: QtGui.QHideEvent) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _refresh(self) -> None:
        current = self._client.queue_snapshot(self._snapshot)
        if current is self._snapshot:
            return
        self._snapshot = current
        self._model.replace(current.rows)
        self._show_next_action(self.table.currentIndex())
        count = Counter(row.state for row in current.rows)
        active = count["reading"] + count["retrying"]
        waiting = count["waiting"] + count["failed_waiting"]
        self.summary.setText(f"In lettura {active}   ·   "
                             f"In coda {count['queued']}   ·   In attesa delle precedenti {waiting}")
        self.caption.setText(f"Tutte le sessioni · Lavori aperti e ultimi {RECENT_LIMIT} esiti."
                             if current.rows else "Nessuna schermata acquisita.")

    @QtCore.pyqtSlot(QtCore.QModelIndex)
    def _show_next_action(self, index: QtCore.QModelIndex) -> None:
        action = ""
        if index.isValid():
            row = self._model.rows[index.row()]
            action = _NEXT_ACTIONS.get(row.state, "")
            if row.state == "unassigned" and not row.attachable:
                action = "Riapri il fascicolo corretto in PEF e riacquisisci la vista."
        self.next_action.setText(action)
        self.next_action.setVisible(bool(action))
