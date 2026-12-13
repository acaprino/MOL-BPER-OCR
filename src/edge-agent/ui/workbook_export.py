"""One background Excel export at a time for both tabs of an Edge Agent window."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Optional

from PyQt6 import QtCore, QtGui, QtWidgets

from local_extraction_client import (
    ExportPendingError, ExportReceipt, ExportStatus, LocalExtractionClient, PracticeExportBlocked,
    PracticeExportReceipt,
)
from practice_versions import PracticeExportStatus, format_local
from .widgets import default_export_name

ReasonPrompt = Callable[[QtWidgets.QWidget, str, str], Optional[str]]


def ask_reason(parent: QtWidgets.QWidget, title: str, label: str) -> Optional[str]:
    """A mandatory free-text reason; None when the operator cancels."""
    while True:
        text, accepted = QtWidgets.QInputDialog.getText(parent, title, label)
        if not accepted:
            return None
        if text.strip():
            return text.strip()
        QtWidgets.QMessageBox.warning(parent, title, "Il motivo è obbligatorio.")


def practice_of_session(client: LocalExtractionClient, job_id: str | None) -> str | None:
    """The most recent PEF practice of a session that has no row without a practice number."""
    if not job_id:
        return None
    records = client.get_practices(job_id)
    numbers = [record.practice_number for record in records if record.practice_number]
    if not numbers or any(not record.practice_number for record in records):
        return None
    return numbers[-1]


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
        self._selected: str | None = None
        # (number, directory, unregistered) of the practice export waiting for pending edits.
        self._practice_request: tuple[str, str, bool] | None = None
        self._last_directory = ""
        self._practice_number: str | None = None  # the practice being exported, None for a session export
        self.reason_prompt: ReasonPrompt = ask_reason
        self._completed.connect(self._finish, QtCore.Qt.ConnectionType.QueuedConnection)
        client.frame_queued.connect(self._on_session_activity)
        client.frame_finished.connect(self._on_session_activity)
        client.practices_updated.connect(self._on_session_activity)

    @property
    def busy(self) -> bool:
        return self._owner is not None

    @staticmethod
    def bind_shortcut(button: QtWidgets.QPushButton) -> None:
        # A shortcut on the button itself is reset whenever its caption changes.
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+E"), button, activated=button.click)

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

    def _explain_blocked(self, owner: QtWidgets.QWidget, scope: str, status: ExportStatus) -> None:
        """Readings still open: nothing is exported until they are done (no partial export, ADR 0058)."""
        title = "Letture da verificare" if status.unresolved else "Letture in corso"
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Warning, title, scope, parent=owner)
        box.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        lines = ["L’Excel si esporta solo quando tutte le letture sono concluse. "
                 "I dati restano nella sessione e puoi riprenderli in seguito."]
        if status.unresolved:
            lines.append("Controlla in Coda le letture da verificare.")
        box.setInformativeText("\n\n".join(lines))
        back = box.addButton("Attendi" if not status.unresolved else "Torna ai dati",
                             QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()

    def start(self, owner: QtWidgets.QWidget, job_id: str | None,
              log: Callable[[str], None] | None = None) -> None:
        """The session Excel, only for rows without a PEF number; a session of PEF rows exports its practice."""
        if self.busy or self._pending_edits:
            return
        number = practice_of_session(self._client, job_id)
        if number is not None:
            self.start_practice(owner, number, log)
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
            if status.incomplete:
                self._explain_blocked(owner, scope, status)
                self._release(False)
                return
            proposed = default_export_name()
            path, _ = QtWidgets.QFileDialog.getSaveFileName(owner, scope, proposed, "File Excel (*.xlsx)")
            if not path:
                self._release(False)
                return
            # Choosing a file can move focus and submit the current editor.
            self._selected = path
            self._start_selected()
        except Exception as exc:
            self._finish("", None, exc)

    # ------------------------------------------------------------------ one PEF practice (ADR 0056, 0057)

    def update_practice_controls(self, button: QtWidgets.QPushButton, summary: QtWidgets.QLabel, number: str,
                                 job_id: str | None = None) -> None:
        """«Esporta pratica N» and the practice summary: last version, changes since, what is missing."""
        caption = "Esportazione in corso…" if self.busy else f"Esporta pratica {number}"
        if button.text() != caption:
            button.setText(caption)
        button.setEnabled(not self.busy and not self._pending_edits)
        summary.setVisible(True)
        summary.setText(self.practice_summary(number, job_id))

    def practice_summary(self, number: str, job_id: str | None = None) -> str:
        """E.g. "Pratica 31 · ultima versione v2 (…) · modificata dopo l'export · pronta per la v3"."""
        status = self._client.practice_export_status(number)
        written = [entry for entry in self._client.practice_history(number).exports if entry.outcome == "scritta"]
        parts = [f"Pratica {number}"]
        if written:
            last = written[-1]
            parts.append(f"ultima versione v{last.version} ({format_local(last.at)})")
            if status.identical_to != last.version:
                parts.append("modificata dopo l'export")
        if status.missing_views:
            count = len(status.missing_views)
            parts.append("manca 1 vista obbligatoria" if count == 1 else f"mancano {count} viste obbligatorie")
        elif status.complete:
            parts.append(f"pronta per la v{status.next_version}")
        else:
            parts.append("non ancora completa")
        if status.contradicted:
            parts.append("letture diverse dalle correzioni: " + ", ".join(status.contradicted))
        others = [session.ref.label for session in self._client.practice_sessions(number)
                  if session.ref.job != job_id]
        if others and job_id is not None:
            parts.append("presente anche in " + ", ".join(others))
        elif len(others) > 1:
            parts.append("presente in " + ", ".join(others))
        return " · ".join(parts)

    def start_practice(self, owner: QtWidgets.QWidget, number: str,
                       log: Callable[[str], None] | None = None) -> None:
        """Export the practice complete; when it is not, explain why and offer what unblocks it.

        There is no partial export (ADR 0058): an incomplete practice stays in progress.
        """
        if self.busy or self._pending_edits:
            return
        unregistered = False
        while True:
            status = self._client.practice_export_status(number)
            if status.complete:
                break
            choice = self._blocked(owner, number, status)
            if choice is None:
                return
            if choice == "unregistered":
                unregistered = True
                break
        title = (f"Cartella per la copia non registrata della pratica {number}" if unregistered
                 else f"Cartella per {status.file_name}")
        directory = QtWidgets.QFileDialog.getExistingDirectory(owner, title, self._last_directory)
        if not directory:
            return
        self._last_directory = directory
        self._owner, self._job_id, self._log = owner, number, log
        self._practice_number = number
        self._edit_failed = False
        self.changed.emit("")
        self._practice_request = number, directory, unregistered
        self._start_selected()

    def _blocked(self, owner: QtWidgets.QWidget, number: str, status: PracticeExportStatus) -> str | None:
        """'retry' after a decision, 'unregistered', or None to go back."""
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Warning, "Pratica non completa",
                                    f"La pratica {number} non è ancora completa e resta in lavorazione:",
                                    parent=owner)
        box.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        lines = [f"• {line}" for line in (*status.blocker_lines(), *status.info_lines())]
        lines.append("Si esporta solo la pratica completa. I dati restano nell'archivio: completa le viste "
                     "o le letture mancanti, anche in un'altra sessione, ed esporta di nuovo.")
        box.setInformativeText("\n".join(lines))
        actions: dict[QtWidgets.QAbstractButton, Callable[[], str | None]] = {}
        for _, refs in status.identity_conflict:
            for ref in refs:
                button = box.addButton(f"Escludi {ref.label}…", QtWidgets.QMessageBox.ButtonRole.ActionRole)
                actions[button] = lambda ref=ref: self._exclude(owner, number, ref)
        for view in status.missing_views:
            button = box.addButton(f"Vista non disponibile: {view}…", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            actions[button] = lambda view=view: self._declare_unavailable(owner, number, view)
        if status.complete_but_unrecordable:
            button = box.addButton("Salva copia non registrata…", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            actions[button] = lambda: "unregistered"
        back = box.addButton("Chiudi", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        action = actions.get(box.clickedButton())
        return action() if action is not None else None

    def _exclude(self, owner: QtWidgets.QWidget, number: str, ref: object) -> str | None:
        reason = self.reason_prompt(owner, "Motivo dell'esclusione",
                                    f"Perché la {ref.label.split(' · ')[0]} non appartiene alla pratica {number}?")
        if not reason:
            return "retry"
        try:
            self._client.exclude_practice_session(number, ref.job, reason)
        except (ValueError, OSError) as exc:
            QtWidgets.QMessageBox.warning(owner, "Esclusione non riuscita", str(exc))
        return "retry"

    def _declare_unavailable(self, owner: QtWidgets.QWidget, number: str, view: str) -> str | None:
        """Lead decision 1: a mandatory view the bank does not show, declared with a reason."""
        reason = self.reason_prompt(owner, "Vista non disponibile",
                                    f"Perché la vista «{view}» non è disponibile per la pratica {number}?")
        if not reason:
            return "retry"
        sessions = [session for session in self._client.practice_sessions(number) if session.excluded_reason is None]
        if not sessions:
            return "retry"
        job = sessions[-1].ref.job
        try:
            self._client.record_navigation_decision(job, f"pef:{number}", view, "skip",
                                                    self._client.last_accepted_sequence(job), reason=reason)
        except (ValueError, OSError) as exc:
            QtWidgets.QMessageBox.warning(owner, "Decisione non registrata", str(exc))
        return "retry"

    def _save_practice(self, number: str, directory: str, unregistered: bool) -> None:
        try:
            if unregistered:
                path = self._client.export_unregistered_copy(number, directory)
                receipt = PracticeExportReceipt(number, None, "non registrata", Path(path), None, False)
            else:
                receipt = self._client.export_practice(number, directory)
        except Exception as exc:
            self._completed.emit(directory, None, exc)
        else:
            self._completed.emit(str(receipt.path), receipt, None)

    def _failed_version(self, number: str) -> int | None:
        try:
            exports = self._client.practice_history(number).exports
        except Exception:
            return None
        return exports[-1].version if exports and exports[-1].outcome == "non riuscita" else None

    def _report_practice(self, receipt: PracticeExportReceipt) -> None:
        name = receipt.path.name
        if receipt.version is None:
            title, text = "Copia non registrata salvata", (
                f"Pratica {receipt.number}: copia non registrata salvata in {name}. "
                "L'archivio non ha registrato una versione.")
        else:
            title = "Excel salvato"
            text = f"Pratica {receipt.number} esportata come versione {receipt.version}: {name}."
            if receipt.identical_to is not None:
                text += f" Il contenuto è identico alla versione {receipt.identical_to}."
            if not receipt.outcome_recorded:
                text += f"\n\nFile scritto, ma l'esito della versione {receipt.version} non è stato registrato."
        if self._log:
            self._log(f"Excel della pratica {receipt.number} salvato: {name}")
        QtWidgets.QMessageBox.information(self._owner, title, text)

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
        path = self._selected
        self._selected = None
        if self._edit_failed:
            self._finish(path, None, RuntimeError("La modifica della cella non è stata salvata. "
                                                "Verifica i dati prima di ripetere l'esportazione."))
            return
        try:
            QtCore.QThreadPool.globalInstance().start(lambda: self._save(job_id, path))
        except Exception as exc:
            self._finish(path, None, exc)

    def _save(self, job_id: str, path: str) -> None:
        try:
            receipt = self._client.export_workbook_with_status(job_id, path)
        except Exception as exc:
            self._completed.emit(path, None, exc)
        else:
            self._completed.emit(path, receipt, None)

    @QtCore.pyqtSlot(str, object, object)
    def _finish(self, path: str, receipt: object, error: Exception | None) -> None:
        if self._practice_number is not None:
            try:
                if isinstance(receipt, PracticeExportReceipt):
                    self._report_practice(receipt)
                elif isinstance(error, FileExistsError):
                    QtWidgets.QMessageBox.warning(
                        self._owner, "File già presente",
                        f"Nella cartella esiste già {Path(error.filename or path).name}. Scegli un'altra cartella.")
                elif isinstance(error, PracticeExportBlocked):
                    QtWidgets.QMessageBox.warning(self._owner, "Pratica non completa", str(error))
                elif error is not None:
                    detail = str(error) or type(error).__name__
                    if self._log:
                        self._log(f"[ERROR] Export della pratica {self._practice_number} fallita: "
                                  f"{type(error).__name__}")
                    text = f"Esportazione della pratica {self._practice_number} non riuscita."
                    failed = self._failed_version(self._practice_number)
                    if failed is not None:
                        text += f" La versione {failed} resta registrata come non riuscita."
                    QtWidgets.QMessageBox.critical(self._owner, "Salvataggio non riuscito", f"{text}\n\n{detail}")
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
                QtWidgets.QMessageBox.information(self._owner, "Excel salvato", text)
        finally:
            self._release(error is None)

    def _release(self, success: bool) -> None:
        self._owner = None
        self._job_id = None
        self._practice_number = None
        self._log = None
        self.changed.emit("")
        self.settled.emit(success)
