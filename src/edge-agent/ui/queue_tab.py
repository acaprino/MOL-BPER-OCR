"""Live view of screenshot work and unresolved readings across capture sessions."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from PyQt6 import QtCore, QtGui, QtWidgets

from local_extraction_client import LocalExtractionClient
from work_queue import EXCLUDABLE_STATES, NOTE_CONFLICT_ACTION, RECENT_LIMIT, QueueRow, QueueSnapshot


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
    "note_conflict": "Nota · verifica cifre e segni",
    "unassigned": "Letta · pratica da associare",
    "conflict": "Conflitto · pratica diversa allo scatto",
    "uncertain": "Elaborata · identificazione incerta",
    "failed": "Lettura fallita",
    "timed_out": "Tempo di lettura scaduto",
    "replaced": "Lettura sostituita da una nuova acquisizione",
    "excluded": "Esclusa dall’operatore",
    "accepted": "Accettata incompleta dall’operatore",
    "storage_error": "Archivio non disponibile",
}
_NEXT_ACTIONS = {
    "note_conflict": NOTE_CONFLICT_ACTION,
    "unassigned": "Mostra la testata PEF del fascicolo per associare la lettura.",
    "conflict": "Verifica numero pratica e NDG sulla stessa testata PEF. Riapri la pratica corretta e riacquisisci la vista.",
    "uncertain": "Verifica numero pratica e NDG sulla testata PEF prima di esportare.",
    "failed": "Riapri la schermata in PEF e riacquisiscila. Se non serve più, escludila indicando il motivo.",
    "timed_out": "Riapri la schermata in PEF e riacquisiscila. Se non serve più, escludila indicando il motivo.",
    "incomplete": ("Mostra i campi della vista e acquisiscila di nuovo. Se in banca i campi sono davvero vuoti, "
                   "accettala così indicando il motivo e correggi a mano i campi mancanti."),
    "storage_error": "Ripristina l’accesso all’archivio prima di riprendere la cattura.",
}


def reading_status(row: QueueRow) -> str:
    if row.state == "unassigned" and not row.attachable:
        return "Letta · da riacquisire"
    return _STATES[row.state]


def _can_exclude(row: QueueRow | None) -> bool:
    return bool(row and row.needs_review and not row.attachable and row.state in EXCLUDABLE_STATES)


def _can_accept(row: QueueRow | None) -> bool:
    return bool(row and row.state == "incomplete")


class _QueueModel(QtCore.QAbstractTableModel):
    headers = ("Sessione", "Cattura", "Schermata", "Stato", "Pratica")

    def __init__(self, parent: QtCore.QObject) -> None:
        super().__init__(parent)
        self.rows: tuple[QueueRow, ...] = ()

    def replace(self, rows: tuple[QueueRow, ...]) -> None:
        if len(rows) == len(self.rows) and all(
            (old.job_id, old.sequence) == (new.job_id, new.sequence) for old, new in zip(self.rows, rows)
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
        return (row.session, str(row.sequence + 1), row.page, reading_status(row), practice)[index.column()]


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
        self.review_filter = QtWidgets.QCheckBox("Mostra solo da verificare (0)", self)
        self.review_filter.toggled.connect(self._render_rows)
        layout.addWidget(self.review_filter)
        self.table = QtWidgets.QTableView(self)
        self.table.setAccessibleName("Coda di elaborazione di tutte le sessioni")
        self.table.setModel(self._model)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        for column in (0, 1):
            header.setSectionResizeMode(column, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        header.resizeSection(4, 155)
        for column in (2, 3):
            header.setSectionResizeMode(column, QtWidgets.QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        self.caption = QtWidgets.QLabel(self)
        layout.addWidget(self.caption)
        self.next_action = QtWidgets.QLabel(self)
        self.next_action.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.next_action.setWordWrap(True)
        self.next_action.hide()
        self.exclude_button = QtWidgets.QPushButton("Escludi questa lettura", self)
        self.exclude_button.clicked.connect(self._exclude_selected)
        self.exclude_button.hide()
        self.accept_button = QtWidgets.QPushButton("Accetta così", self)
        self.accept_button.setToolTip("Accetta la lettura incompleta: i campi letti valgono, quelli vuoti si correggono a mano")
        self.accept_button.clicked.connect(self._accept_selected)
        self.accept_button.hide()
        actions = QtWidgets.QHBoxLayout()
        actions.addWidget(self.next_action, 1)
        actions.addWidget(self.exclude_button)
        actions.addWidget(self.accept_button)
        layout.addLayout(actions)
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
        self._render_rows()
        count = Counter(row.state for row in current.rows)
        active = count["reading"] + count["retrying"]
        waiting = count["waiting"] + count["failed_waiting"]
        self.summary.setText(f"In lettura {active}   ·   "
                             f"In coda {count['queued']}   ·   In attesa delle precedenti {waiting}")

    def _render_rows(self) -> None:
        if self._snapshot is None:
            return
        current_index = self.table.currentIndex()
        selected = self._row_at(current_index)
        rows = self._snapshot.rows
        review_rows = tuple(row for row in rows if row.needs_review)
        self.review_filter.setText(f"Mostra solo da verificare ({len(review_rows)})")
        filtering = self.review_filter.isChecked()
        visible = review_rows if filtering else rows
        self._model.replace(visible)
        if selected is not None:
            for position, row in enumerate(visible):
                if (row.job_id, row.sequence) == (selected.job_id, selected.sequence):
                    self.table.setCurrentIndex(self._model.index(position, current_index.column()))
                    break
        self._show_next_action(self.table.currentIndex())
        if filtering:
            caption = "Tutte le sessioni · Letture da verificare." if visible else "Nessuna lettura da verificare."
        elif rows:
            caption = f"Tutte le sessioni · Letture aperte e da verificare, ultimi {RECENT_LIMIT} altri esiti."
        else:
            caption = "Nessuna schermata acquisita."
        self.caption.setText(caption)

    def _row_at(self, index: QtCore.QModelIndex) -> QueueRow | None:
        if index.isValid() and 0 <= index.row() < len(self._model.rows):
            return self._model.rows[index.row()]
        return None

    @QtCore.pyqtSlot(QtCore.QModelIndex)
    def _show_next_action(self, index: QtCore.QModelIndex) -> None:
        row = self._row_at(index)
        action = ""
        if row is not None:
            action = _NEXT_ACTIONS.get(row.state, "")
            if row.state == "unassigned" and not row.attachable:
                action = "Riapri il fascicolo corretto in PEF e riacquisisci la vista."
            elif row.state == "excluded" and row.exclusion_reason:
                action = f"Motivo dell’esclusione · {row.exclusion_reason}"
            elif row.state == "accepted" and row.exclusion_reason:
                action = f"Motivo dell’accettazione · {row.exclusion_reason}"
        self.next_action.setText(action)
        self.next_action.setVisible(bool(action))
        self.exclude_button.setVisible(_can_exclude(row))
        self.accept_button.setVisible(_can_accept(row))

    @QtCore.pyqtSlot()
    def _exclude_selected(self) -> None:
        row = self._row_at(self.table.currentIndex())
        if row is None or not _can_exclude(row):
            return
        kept = ("La lettura non è riuscita e non conta per la pratica."
                if row.state in {"failed", "timed_out"} else "Lo scatto resta nell’archivio.")
        self._close_reading(row, "Escludi questa lettura", f"{kept} Indica il motivo dell’esclusione.",
                            "Indica un motivo per escludere la lettura.", "Esclusione non riuscita",
                            self._client.exclude_reading)

    @QtCore.pyqtSlot()
    def _accept_selected(self) -> None:
        row = self._row_at(self.table.currentIndex())
        if row is None or not _can_accept(row):
            return
        self._close_reading(row, "Accetta così",
                            "I campi letti valgono per la pratica; quelli vuoti li correggi a mano in Dati estratti. "
                            "Indica il motivo, per esempio che in banca il campo è vuoto.",
                            "Indica un motivo per accettare la lettura.", "Accettazione non riuscita",
                            self._client.accept_reading)

    def _close_reading(self, row: QueueRow, title: str, prompt: str, missing_reason: str, failure: str,
                       close: Callable[[str, int, str], None]) -> None:
        """Ask a reason, then close the reading to review; the operator signs the decision (12/12/2026)."""
        reason, confirmed = QtWidgets.QInputDialog.getText(
            self, title, f"{row.session} · Cattura {row.sequence + 1}\n{prompt}",
        )
        if not confirmed:
            return
        reason = reason.strip()
        if not reason:
            QtWidgets.QMessageBox.warning(self, title, missing_reason)
            return
        try:
            close(row.job_id, row.sequence, reason)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, title, str(exc))
        except (OSError, RuntimeError):
            QtWidgets.QMessageBox.warning(self, failure, "Verifica l’accesso all’archivio e riprova.")
        finally:
            self._refresh()
