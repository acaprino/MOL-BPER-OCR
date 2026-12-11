"""One background Excel export at a time for both tabs of an Edge Agent window."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6 import QtCore, QtWidgets

from capture_navigation import PracticeCoverage
from local_extraction_client import (
    ExportPendingError, ExportReceipt, ExportStatus, LedgerUnavailableError, LocalExtractionClient,
    PracticeExportReceipt, PracticeIncompleteError,
)
from .practice_dialogs import LOOSE_ROWS, PracticeExportDialog
from .widgets import default_export_name


class WorkbookExport(QtCore.QObject):
    settled = QtCore.pyqtSignal(bool)
    changed = QtCore.pyqtSignal(str)  # Empty means all sessions.
    _completed = QtCore.pyqtSignal(str, object, object)

    def __init__(self, client: LocalExtractionClient, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent)
        self._client = client
        self._owner: QtWidgets.QWidget | None = None
        self._job_id: str | None = None
        self._log: Callable[[str], None] | None = None
        self._pending_edits = False
        self._edit_failed = False
        self._selected: tuple[str, bool] | None = None
        # (practice, directory, partial reason, unregistered) of the practice export waiting to start.
        self._practice_request: tuple[str, str, str | None, bool] | None = None
        self._last_directory = ""
        # Replaced in tests; returns the dialog after exec().
        self.practice_dialog: Callable[..., PracticeExportDialog] = self._run_practice_dialog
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
        summary.setVisible(bool(job_id and (status.practices or status.incomplete)))
        if job_id and (status.practices or status.incomplete):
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
        result = f"Excel · Intera {self._client.session_label(job_id)} · {practices} · {pending}"
        if status.unresolved == 1:
            result += " · 1 lettura da verificare"
        elif status.unresolved:
            result += f" · {status.unresolved} letture da verificare"
        return result

    def _confirm_export(
        self, owner: QtWidgets.QWidget, scope: str, status: ExportStatus, coverage: tuple[PracticeCoverage, ...],
    ) -> bool:
        explanation = []
        if status.incomplete:
            title = "Letture da verificare" if status.unresolved else "Letture in corso"
            icon = QtWidgets.QMessageBox.Icon.Warning
            explanation.append("L’Excel parziale includerà le pratiche disponibili al momento del salvataggio.")
            if status.unresolved:
                explanation.append("Controlla in Coda le letture da verificare.")
        else:
            title = "Viste da acquisire"
            icon = QtWidgets.QMessageBox.Icon.Information
        box = QtWidgets.QMessageBox(icon, title, scope, parent=owner)
        box.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        views = [
            f"Pratica {item.practice_number} · {item.total - len(item.missing)} di {item.total} viste obbligatorie acquisite"
            f"\nDa acquisire · {', '.join(item.missing)}"
            for item in coverage
        ]
        if len(views) == 1:
            explanation.append(views[0])
        elif views:
            explanation.append(f"{len(views)} pratiche con viste ancora da acquisire. Apri i dettagli per vedere quali.")
            box.setDetailedText("\n\n".join(views))
        box.setInformativeText("\n\n".join(explanation))
        back_label = "Attendi" if status.pending and not status.unresolved else "Torna ai dati"
        back = box.addButton(back_label, QtWidgets.QMessageBox.ButtonRole.RejectRole)
        save_label = "Esporta parziale" if status.incomplete else "Continua al salvataggio"
        proceed = box.addButton(save_label, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(back if status.incomplete else proceed)
        box.setEscapeButton(back)
        box.exec()
        return box.clickedButton() is proceed

    @staticmethod
    def _run_practice_dialog(client: LocalExtractionClient, job: str, owner: QtWidgets.QWidget,
                             preferred: str | None) -> PracticeExportDialog:
        dialog = PracticeExportDialog(client, job, owner, preferred)
        dialog.exec()
        return dialog

    def start(self, owner: QtWidgets.QWidget, job_id: str | None,
              log: Callable[[str], None] | None = None, preferred_practice: str | None = None) -> None:
        """Numbered practices: one versioned Excel per practice. Loose rows: the session Excel (ADR 0057)."""
        if self.busy or self._pending_edits:
            return
        if not job_id or not (status := self._client.export_status(job_id)).practices:
            QtWidgets.QMessageBox.warning(
                owner, "Niente da esportare",
                "Non c'è ancora niente da esportare. Avvia la cattura e attendi almeno un'estrazione.",
            )
            return
        if self._client.numbered_practices(job_id):
            choice = self.practice_dialog(self._client, job_id, owner, preferred_practice).choice
            if choice is None:
                return
            target, reason = choice
            if target != LOOSE_ROWS:
                self._start_practice(owner, job_id, target, reason, log)
                return
        self._owner, self._job_id, self._log = owner, job_id, log
        self._edit_failed = False
        self.changed.emit("")
        try:
            scope = self._scope(job_id, status)
            coverage: tuple[PracticeCoverage, ...] = ()
            if status.incomplete and not self._confirm_export(owner, scope, status, coverage):
                self._release(False)
                return
            proposed = default_export_name(partial=status.incomplete)
            path, _ = QtWidgets.QFileDialog.getSaveFileName(owner, scope, proposed, "File Excel (*.xlsx)")
            if not path:
                self._release(False)
                return
            # Choosing a file can move focus and submit the current editor.
            self._selected = path, status.incomplete
            self._start_selected()
        except Exception as exc:
            self._finish("", None, exc)

    def _start_practice(self, owner: QtWidgets.QWidget, job_id: str, practice: str, reason: str | None,
                        log: Callable[[str], None] | None) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(
            owner, f"Cartella per l'Excel della pratica {practice}", self._last_directory)
        if not directory:
            return
        self._last_directory = directory
        self._owner, self._job_id, self._log = owner, job_id, log
        self._edit_failed = False
        self.changed.emit("")
        self._practice_request = practice, directory, reason, False
        self._start_selected()

    def _start_selected(self) -> None:
        job_id = self._job_id
        if self._practice_request is not None and not self._pending_edits and job_id is not None:
            request, self._practice_request = self._practice_request, None
            if self._edit_failed:
                self._finish(request[1], None, RuntimeError("La modifica della cella non è stata salvata. "
                                                            "Verifica i dati prima di ripetere l'esportazione."))
                return
            try:
                QtCore.QThreadPool.globalInstance().start(lambda: self._save_practice(*request))
            except Exception as exc:
                self._finish(request[1], None, exc)
            return
        if self._selected is None or self._pending_edits or job_id is None:
            return
        path, allow_pending = self._selected
        self._selected = None
        if self._edit_failed:
            self._finish(path, None, RuntimeError("La modifica della cella non è stata salvata. "
                                                "Verifica i dati prima di ripetere l'esportazione."))
            return
        try:
            QtCore.QThreadPool.globalInstance().start(lambda: self._save(job_id, path, allow_pending))
        except Exception as exc:
            self._finish(path, None, exc)

    def _save(self, job_id: str, path: str, allow_pending: bool) -> None:
        try:
            receipt = self._client.export_workbook_with_status(job_id, path, allow_pending=allow_pending)
        except Exception as exc:
            self._completed.emit(path, None, exc)
        else:
            self._completed.emit(path, receipt, None)

    def _save_practice(self, practice: str, directory: str, reason: str | None, unregistered: bool) -> None:
        try:
            receipt = self._client.export_practice(practice, directory, partial_reason=reason,
                                                   unregistered=unregistered)
        except Exception as exc:
            error = exc
            if isinstance(exc, LedgerUnavailableError):
                error = _Unregistered(practice, directory, reason, exc)
            self._completed.emit(directory, None, error)
        else:
            self._completed.emit(receipt.path, receipt, None)

    def _report_practice(self, receipt: PracticeExportReceipt) -> None:
        name = Path(receipt.path).name
        if receipt.registered:
            title = "Excel parziale salvato" if receipt.kind != "completo" else "Excel salvato"
            text = f"Pratica {receipt.practice} · versione v{receipt.version} salvata in\n{receipt.path}"
            if not receipt.confirmed:
                text += ("\n\nIl file è stato scritto ma l'archivio non ne ha registrato la conferma: "
                         "lo storico mostrerà l'esito come ignoto.")
        else:
            title = "Excel NON REGISTRATO salvato"
            text = (f"Pratica {receipt.practice} · {name}\n\nL'archivio non ha registrato l'export. "
                    "Il file è marcato e verrà riconciliato al prossimo avvio.")
        changed = len(receipt.changed)
        text += f"\n\nCampi cambiati rispetto alla versione precedente: {changed}."
        if receipt.contradictions:
            text += "\nAlcune letture recenti contraddicono correzioni precedenti: controlla il foglio «Versioni»."
        if self._log:
            self._log(f"Excel della pratica {receipt.practice} salvato: {name}")
        QtWidgets.QMessageBox.information(self._owner, title, text)

    @QtCore.pyqtSlot(str, object, object)
    def _finish(self, path: str, receipt: object, error: Exception | None) -> None:
        if isinstance(error, _Unregistered):
            answer = QtWidgets.QMessageBox.question(
                self._owner, "Archivio non disponibile",
                "L'archivio non registra l'export e nessun file è stato scritto.\n\n"
                "Vuoi salvare comunque un Excel marcato NON REGISTRATO? Verrà riconciliato al riavvio.",
            )
            if answer == QtWidgets.QMessageBox.StandardButton.Yes:
                self._practice_request = error.practice, error.directory, error.reason, True
                self._start_selected()
                return
            self._release(False)
            return
        if isinstance(receipt, PracticeExportReceipt) or (error is not None and self._practice_failure(error)):
            try:
                if isinstance(receipt, PracticeExportReceipt):
                    self._report_practice(receipt)
            finally:
                self._release(error is None)
            return
        try:
            if isinstance(error, ExportPendingError):
                QtWidgets.QMessageBox.warning(self._owner, "Verifica letture", str(error))
            elif error is not None:
                detail = str(error) or type(error).__name__
                if self._log:
                    self._log(f"[ERROR] Export Excel fallita: {detail}")
                QtWidgets.QMessageBox.critical(
                    self._owner, "Salvataggio non riuscito", f"Non riesco a salvare il file:\n{detail}",
                )
            elif self._job_id and receipt is not None:
                written = receipt.written
                if self._log:
                    self._log(f"Export Excel salvata in: {path} ({written} pratiche)")
                status = self._client.export_status(self._job_id)
                count = "1 pratica salvata" if written == 1 else f"{written} pratiche salvate"
                text = f"{self._client.session_label(self._job_id)} · {count} in\n{path}"
                if status.pending:
                    text += "\n\nCi sono letture in sospeso. Verifica i risultati quando terminano."
                if receipt.unresolved or status.unresolved:
                    text += "\n\nControlla in Coda le letture da verificare."
                if status.outdated:
                    text += "\n\nSono disponibili nuovi dati. Esporta di nuovo per aggiornare l’Excel."
                QtWidgets.QMessageBox.information(
                    self._owner, "Excel parziale salvato" if receipt.partial else "Excel salvato", text,
                )
        finally:
            self._release(error is None)

    def _practice_failure(self, error: Exception) -> bool:
        """Show a practice export refusal; True when it was one."""
        if isinstance(error, PracticeIncompleteError):
            QtWidgets.QMessageBox.warning(self._owner, "Pratica incompleta", str(error))
            return True
        if isinstance(error, FileExistsError):
            QtWidgets.QMessageBox.warning(self._owner, "File già presente",
                                          f"{error}\n\nScegli un'altra cartella: l'export non sovrascrive un file.")
            return True
        return False

    def _release(self, success: bool) -> None:
        self._owner = None
        self._job_id = None
        self._log = None
        self.changed.emit("")
        self.settled.emit(success)


class _Unregistered(Exception):
    """The ledger refused the export: the GUI may offer the marked, unregistered file."""

    def __init__(self, practice: str, directory: str, reason: str | None, cause: Exception) -> None:
        super().__init__(str(cause))
        self.practice, self.directory, self.reason = practice, directory, reason
