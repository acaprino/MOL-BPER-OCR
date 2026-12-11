"""Export of one practice and its read-only history (ADR 0056, 0057)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6 import QtCore, QtWidgets

import practice_ledger as kinds
from local_extraction_client import LocalExtractionClient
from practice_ledger import LedgerEntry

LOOSE_ROWS = ""  # combo data of the rows without a practice number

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


def _value(value: object) -> str:
    return "(vuoto)" if value in (None, "") else f"«{value}»"


def describe_entry(entry: LedgerEntry) -> tuple[str, str]:
    """(kind, detail) of a ledger entry, in the operator's words."""
    data = entry.data
    if entry.kind == kinds.ACQUISITION:
        detail = f"g{data['g']} · {data.get('session_label', '')} · scatto {int(data['sequence']) + 1}"
        if data.get("page"):
            detail += f" · {data['page']}"
        if data.get("riconciliata"):
            detail += " · registrata al riavvio"
        return "Acquisizione", detail
    if entry.kind == kinds.CORRECTION:
        return "Correzione", (f"{data.get('field')} · {data.get('session_label', '')} · "
                              f"prima {_value(data.get('before'))}, dopo {_value(data.get('after'))}")
    if entry.kind == kinds.VIEW_UNAVAILABLE:
        return "Vista non disponibile", f"{data.get('view')} · motivo: {data.get('reason')}"
    if entry.kind == kinds.SESSION_EXCLUDED:
        return "Sessione esclusa", f"{data.get('session_label')} · motivo: {data.get('reason')}"
    if entry.kind == kinds.SESSION_READMITTED:
        reason = f" · motivo: {data['reason']}" if data.get("reason") else ""
        return "Sessione riammessa", f"{data.get('session_label')}{reason}"
    if entry.kind == kinds.RESTORE:
        return "Ripristino", f"archivio ripristinato dalla copia {data.get('snapshot') or 'indicata'}"
    if entry.kind == kinds.EXPORT_STARTED:
        reason = f" · motivo: {data['reason']}" if data.get("reason") else ""
        return "Export avviato", (f"v{data['v']} · {str(data.get('export_kind', '')).upper()} · "
                                  f"{data.get('file_name')} · sessioni: {', '.join(data.get('sessions') or [])}{reason}")
    if entry.kind == kinds.EXPORT_CONFIRMED:
        return "Export confermato", f"v{data['v']} · SHA-256 {data.get('sha256')}"
    if entry.kind == kinds.EXPORT_FAILED:
        return "Export non riuscito", f"v{data['v']} · nessun file scritto ({data.get('error')})"
    if entry.kind == kinds.EXPORT_UNREGISTERED:
        return "Export non registrato", (f"{data.get('file_name')} · di {data.get('exported_by')} il {data.get('at')} · "
                                         "riconciliato al riavvio")
    return entry.kind, ""


class PracticeHistoryDialog(QtWidgets.QDialog):
    """«Storico versioni»: exports, acquisitions, corrections, decisions and sessions. Read only."""

    COLUMNS = ("Data (UTC)", "Voce", "Dettaglio", "Operatore", "Utente Windows")

    def __init__(self, client: LocalExtractionClient, practice: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Storico versioni · Pratica {practice}")
        layout = QtWidgets.QVBoxLayout(self)
        versions = client.practice_versions(practice)
        lines = [f"v{item.version} · {item.kind.upper()} · {item.outcome} · {item.at} · {item.operator}"
                 for item in versions]
        summary = QtWidgets.QLabel("Versioni esportate: " + ("; ".join(lines) if lines else "nessuna"), self)
        summary.setWordWrap(True)
        layout.addWidget(summary)
        entries = client.practice_history(practice)
        self.table = QtWidgets.QTableWidget(len(entries), len(self.COLUMNS), self)
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        for row, entry in enumerate(entries):
            kind, detail = describe_entry(entry)
            for col, text in enumerate((entry.at, kind, detail, entry.operator or "non indicato", entry.windows_user)):
                item = QtWidgets.QTableWidgetItem(text)
                item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled | QtCore.Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(row, col, item)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        close = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.resize(980, 480)


class PracticeExportDialog(QtWidgets.QDialog):
    """Choose a practice of the session and export it complete or, with a reason, partial.

    The same dialog holds the decisions that unblock a practice: a mandatory view declared
    unavailable and a session excluded or readmitted, each with its reason in the ledger.
    """

    def __init__(self, client: LocalExtractionClient, job: str, parent: QtWidgets.QWidget | None = None,
                 preferred: str | None = None, reason_prompt: ReasonPrompt = ask_reason) -> None:
        super().__init__(parent)
        self._client = client
        self._job = job
        self._reason_prompt = reason_prompt
        # (target, partial reason): target is a practice number or LOOSE_ROWS.
        self.choice: tuple[str, Optional[str]] | None = None
        self.setWindowTitle("Esporta pratica")

        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.target_combo = QtWidgets.QComboBox(self)
        for number in client.numbered_practices(job):
            self.target_combo.addItem(f"Pratica {number}", number)
        if client.unnumbered_count(job):
            self.target_combo.addItem("Righe senza numero pratica (Excel della sessione)", LOOSE_ROWS)
        if preferred is not None and (index := self.target_combo.findData(preferred)) >= 0:
            self.target_combo.setCurrentIndex(index)
        form.addRow("Esporta", self.target_combo)
        layout.addLayout(form)

        self.status_label = QtWidgets.QLabel(self)
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status_label)

        self.sessions_table = QtWidgets.QTableWidget(0, 2, self)
        self.sessions_table.setHorizontalHeaderLabels(("Sessione", "Stato"))
        self.sessions_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sessions_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.sessions_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.sessions_table.horizontalHeader().setStretchLastSection(True)
        self.sessions_table.verticalHeader().setVisible(False)
        layout.addWidget(self.sessions_table)
        session_buttons = QtWidgets.QHBoxLayout()
        self.exclude_button = QtWidgets.QPushButton("Escludi sessione…", self)
        self.readmit_button = QtWidgets.QPushButton("Riammetti", self)
        session_buttons.addWidget(self.exclude_button)
        session_buttons.addWidget(self.readmit_button)
        session_buttons.addStretch(1)
        layout.addLayout(session_buttons)

        self.views_list = QtWidgets.QListWidget(self)
        layout.addWidget(self.views_list)
        self.unavailable_button = QtWidgets.QPushButton("Vista non disponibile…", self)
        layout.addWidget(self.unavailable_button, 0, QtCore.Qt.AlignmentFlag.AlignLeft)

        buttons = QtWidgets.QDialogButtonBox(self)
        self.complete_button = buttons.addButton("Esporta completo", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        self.partial_button = buttons.addButton("Esporta parziale…", QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)
        close = buttons.addButton("Chiudi", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        layout.addWidget(buttons)

        self.target_combo.currentIndexChanged.connect(self.refresh)
        self.sessions_table.itemSelectionChanged.connect(self._update_session_buttons)
        self.exclude_button.clicked.connect(self._exclude)
        self.readmit_button.clicked.connect(self._readmit)
        self.unavailable_button.clicked.connect(self._declare_unavailable)
        self.complete_button.clicked.connect(self._export_complete)
        self.partial_button.clicked.connect(self._export_partial)
        close.clicked.connect(self.reject)
        self.resize(620, 560)
        self.refresh()

    @property
    def target(self) -> str:
        return self.target_combo.currentData() or LOOSE_ROWS

    def refresh(self) -> None:
        target = self.target
        loose = target == LOOSE_ROWS
        for widget in (self.sessions_table, self.exclude_button, self.readmit_button, self.views_list,
                       self.unavailable_button):
            widget.setVisible(not loose)
        if loose:
            self.status_label.setText("Le righe senza numero pratica si esportano nell'Excel della sessione, "
                                      "senza versione, finché non vengono attribuite a una pratica.")
            self.complete_button.setText("Continua")
            self.complete_button.setEnabled(True)
            self.partial_button.hide()
            return
        self.complete_button.setText("Esporta completo")
        self.partial_button.show()
        status = self._client.practice_status(target)
        lines = []
        if status.complete:
            lines.append(f"Pratica {target} completa: l'Excel unisce {len(status.sessions)} "
                         f"{'sessione' if len(status.sessions) == 1 else 'sessioni'}.")
        else:
            lines.append(f"Pratica {target} incompleta. Per l'export completo manca:")
            lines.extend(f"• {line}" for line in status.blockers)
            lines.append("Puoi esportare un Excel PARZIALE indicando il motivo.")
        for view, reason, operator in status.unavailable_views:
            lines.append(f"Vista dichiarata non disponibile: {view} ({reason}, {operator or 'operatore non indicato'}).")
        for item in status.contradictions:
            lines.append(f"Attenzione: {item.field} era stato corretto in «{item.corrected}» ({item.corrected_in}); "
                         f"la lettura più recente è «{item.read}» ({item.read_in}).")
        self.status_label.setText("\n".join(lines))
        self.complete_button.setEnabled(status.complete)
        self.complete_button.setDefault(status.complete)

        sessions = self._client.practice_sessions(target)
        self.sessions_table.setRowCount(len(sessions))
        for row, (job, label, reason) in enumerate(sessions):
            name = QtWidgets.QTableWidgetItem(label)
            name.setData(QtCore.Qt.ItemDataRole.UserRole, job)
            self.sessions_table.setItem(row, 0, name)
            self.sessions_table.setItem(row, 1, QtWidgets.QTableWidgetItem(
                f"Esclusa · {reason}" if reason is not None else "Inclusa"))
        self.views_list.clear()
        for view in status.missing_views:
            self.views_list.addItem(view)
        self.unavailable_button.setEnabled(bool(status.missing_views))
        self._update_session_buttons()

    def _selected_session(self) -> tuple[str, bool] | None:
        rows = self.sessions_table.selectionModel().selectedRows() if self.sessions_table.selectionModel() else []
        if not rows:
            return None
        item = self.sessions_table.item(rows[0].row(), 0)
        status = self.sessions_table.item(rows[0].row(), 1)
        return item.data(QtCore.Qt.ItemDataRole.UserRole), status.text().startswith("Esclusa")

    def _update_session_buttons(self) -> None:
        selected = self._selected_session()
        self.exclude_button.setEnabled(bool(selected and not selected[1]))
        self.readmit_button.setEnabled(bool(selected and selected[1]))

    def _apply(self, action: Callable[[], None]) -> None:
        try:
            action()
        except (ValueError, OSError) as exc:
            QtWidgets.QMessageBox.warning(self, "Operazione non riuscita", str(exc))
        self.refresh()

    def _exclude(self) -> None:
        selected = self._selected_session()
        if not selected:
            return
        reason = self._reason_prompt(self, "Escludi sessione", "Motivo dell'esclusione dalla pratica:")
        if reason:
            self._apply(lambda: self._client.exclude_session(self.target, selected[0], reason))

    def _readmit(self) -> None:
        selected = self._selected_session()
        if selected:
            self._apply(lambda: self._client.readmit_session(self.target, selected[0]))

    def _declare_unavailable(self) -> None:
        item = self.views_list.currentItem() or (self.views_list.item(0) if self.views_list.count() == 1 else None)
        if item is None:
            QtWidgets.QMessageBox.information(self, "Vista non disponibile", "Seleziona la vista nell'elenco.")
            return
        view = item.text()
        reason = self._reason_prompt(self, "Vista non disponibile",
                                     f"Perché la vista «{view}» non è disponibile per questa pratica?")
        if reason:
            self._apply(lambda: self._client.declare_view_unavailable(self.target, view, reason))

    def _export_complete(self) -> None:
        self.choice = self.target, None
        self.accept()

    def _export_partial(self) -> None:
        reason = self._reason_prompt(self, "Esporta parziale", "Motivo dell'export parziale:")
        if reason:
            self.choice = self.target, reason
            self.accept()
