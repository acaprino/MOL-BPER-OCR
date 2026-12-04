"""One background Excel export at a time for both tabs of an Edge Agent window."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6 import QtCore, QtWidgets

from local_extraction_client import ExportPendingError, ExportStatus, LocalExtractionClient
from .widgets import default_export_name


class WorkbookExport(QtCore.QObject):
    settled = QtCore.pyqtSignal(bool)
    changed = QtCore.pyqtSignal(str)  # Empty means all sessions.
    _completed = QtCore.pyqtSignal(str, int, object)

    def __init__(self, client: LocalExtractionClient, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent)
        self._client = client
        self._owner: QtWidgets.QWidget | None = None
        self._job_id: str | None = None
        self._log: Callable[[str], None] | None = None
        self._pending_edits = False
        self._edit_failed = False
        self._selected: tuple[str, bool] | None = None
        self._completed.connect(self._finish, QtCore.Qt.ConnectionType.QueuedConnection)
        client.frame_queued.connect(self._on_session_activity)
        client.frame_finished.connect(self._on_session_activity)
        client.practices_updated.connect(self._on_session_activity)

    @property
    def busy(self) -> bool:
        return self._owner is not None

    @QtCore.pyqtSlot(str)
    def _on_session_activity(self, job_id: str) -> None:
        self.changed.emit(job_id)

    def update_controls(self, button: QtWidgets.QPushButton, summary: QtWidgets.QLabel, job_id: str | None) -> None:
        status = self._client.export_status(job_id) if job_id else ExportStatus(0, 0, False)
        button.setEnabled(bool(status.practices and not self.busy and not self._pending_edits))
        caption = "Esportazione in corso…" if self.busy else "Esporta Excel"
        if button.text() != caption:
            button.setText(caption)
        summary.setVisible(bool(job_id and (status.practices or status.pending)))
        if job_id and (status.practices or status.pending):
            text = self._scope(job_id, status)
            if status.outdated:
                text += " · Excel da aggiornare"
            summary.setText(text)

    def set_edits_pending(self, pending: bool, failed: bool) -> None:
        self._pending_edits = pending
        if self.busy and failed:
            self._edit_failed = True
        self.changed.emit("")
        self._start_selected()

    def _scope(self, job_id: str, status: ExportStatus) -> str:
        practices = "1 pratica" if status.practices == 1 else f"{status.practices} pratiche"
        pending = "1 lettura in sospeso" if status.pending == 1 else f"{status.pending} letture in sospeso"
        return f"Excel · Intera {self._client.session_label(job_id)} · {practices} · {pending}"

    def _confirm_partial(self, owner: QtWidgets.QWidget, scope: str) -> bool:
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Warning, "Letture in corso", scope, parent=owner)
        box.setInformativeText("L’Excel parziale includerà le pratiche disponibili al momento del salvataggio.")
        wait = box.addButton("Attendi", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        partial = box.addButton("Esporta parziale", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(wait)
        box.setEscapeButton(wait)
        box.exec()
        return box.clickedButton() is partial

    def start(self, owner: QtWidgets.QWidget, job_id: str | None,
              log: Callable[[str], None] | None = None) -> None:
        if self.busy or self._pending_edits:
            return
        if not job_id or not (status := self._client.export_status(job_id)).practices:
            QtWidgets.QMessageBox.warning(
                owner, "Niente da esportare",
                "Non c'è ancora niente da esportare. Avvia la cattura e attendi almeno un'estrazione.",
            )
            return
        self._owner, self._job_id, self._log = owner, job_id, log
        self._edit_failed = False
        self.changed.emit("")
        try:
            scope = self._scope(job_id, status)
            allow_pending = bool(status.pending and self._confirm_partial(owner, scope))
            if status.pending and not allow_pending:
                self._release(False)
                return
            path, _ = QtWidgets.QFileDialog.getSaveFileName(
                owner, scope, default_export_name(), "File Excel (*.xlsx)",
            )
            if not path:
                self._release(False)
                return
            # Choosing a file can move focus and submit the current editor.
            self._selected = path, allow_pending
            self._start_selected()
        except Exception as exc:
            self._finish("", 0, exc)

    def _start_selected(self) -> None:
        job_id = self._job_id
        if self._selected is None or self._pending_edits or job_id is None:
            return
        path, allow_pending = self._selected
        self._selected = None
        if self._edit_failed:
            self._finish(path, 0, RuntimeError("La modifica della cella non è stata salvata. "
                                             "Verifica i dati prima di ripetere l'esportazione."))
            return
        try:
            QtCore.QThreadPool.globalInstance().start(lambda: self._save(job_id, path, allow_pending))
        except Exception as exc:
            self._finish(path, 0, exc)

    def _save(self, job_id: str, path: str, allow_pending: bool) -> None:
        try:
            written = self._client.export_workbook(job_id, path, allow_pending=allow_pending)
        except Exception as exc:
            self._completed.emit(path, 0, exc)
        else:
            self._completed.emit(path, written, None)

    @QtCore.pyqtSlot(str, int, object)
    def _finish(self, path: str, written: int, error: Exception | None) -> None:
        try:
            if isinstance(error, ExportPendingError):
                QtWidgets.QMessageBox.warning(self._owner, "Letture in corso", str(error))
            elif error is not None:
                detail = str(error) or type(error).__name__
                if self._log:
                    self._log(f"[ERROR] Export Excel fallita: {detail}")
                QtWidgets.QMessageBox.critical(
                    self._owner, "Salvataggio non riuscito", f"Non riesco a salvare il file:\n{detail}",
                )
            elif self._job_id:
                if self._log:
                    self._log(f"Export Excel salvata in: {path} ({written} pratiche)")
                status = self._client.export_status(self._job_id)
                count = "1 pratica salvata" if written == 1 else f"{written} pratiche salvate"
                text = f"{self._client.session_label(self._job_id)} · {count} in\n{path}"
                if status.pending:
                    text += "\n\nCi sono letture in sospeso. Verifica i risultati quando terminano."
                if status.outdated:
                    text += "\n\nSono disponibili nuovi dati. Esporta di nuovo per aggiornare l’Excel."
                QtWidgets.QMessageBox.information(
                    self._owner, "Excel parziale salvato" if status.pending else "Excel salvato", text,
                )
        finally:
            self._release(error is None)

    def _release(self, success: bool) -> None:
        self._owner = None
        self._job_id = None
        self._log = None
        self.changed.emit("")
        self.settled.emit(success)
