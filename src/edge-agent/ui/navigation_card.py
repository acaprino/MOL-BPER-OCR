"""Display the capture worker's last navigation update for the operator."""

from __future__ import annotations

from typing import Any

from PyQt6 import QtCore, QtWidgets

from . import icons
from .widgets import Card, VIEW_STATUS_LABELS


_VIEW_GROUPS = {
    "missing": "Da acquisire", "optional": "Se presente",
    "unavailable": "Non applicabile", "captured": "Acquisita",
}
_ACTIONS = {"optional": "Non applicabile", "unavailable": "Ripristina", "captured": "Da riacquisire"}


class NavigationCard(Card):
    availability_requested = QtCore.pyqtSignal(str, str, bool)
    reopen_requested = QtCore.pyqtSignal(str, str)

    def __init__(self, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent=parent)
        heading = QtWidgets.QHBoxLayout()
        heading.addWidget(icons.Illustration("guide", 22, 22))
        title = QtWidgets.QLabel("Guida alla pratica", self)
        title.setObjectName("cardTitle")
        heading.addWidget(title, 1)
        self.content.addLayout(heading)
        self.content.addStretch()
        self._ndg: str | None = None
        self._decision_key: str | None = None
        self._choices: list[tuple[str, str]] = []
        self._skipped: frozenset[str] = frozenset()
        self._pending_view: str | None = None
        self._live = False
        self.current = QtWidgets.QLabel(self)
        self.current.setObjectName("currentView")
        self.next_step = QtWidgets.QLabel(self)
        self.next_step.setObjectName("nextStep")
        # The practice across sessions: where else it was read, what its complete export lacks.
        self.practice_note = QtWidgets.QLabel(self)
        self.practice_note.setProperty("muted", True)
        for label in (self.current, self.next_step, self.practice_note):
            label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            self.content.addWidget(label)
        self.content.addStretch()

        row = QtWidgets.QHBoxLayout()
        self.view_count = QtWidgets.QLabel(self)
        self.view_count.setProperty("muted", True)
        self.content.addWidget(self.view_count)
        self.views = QtWidgets.QComboBox(self)
        self.views.setAccessibleName("Stato delle viste della pratica")
        self.views.setMinimumContentsLength(12)
        self.views.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.availability_button = QtWidgets.QPushButton(self)
        row.addWidget(self.views, 1)
        row.addWidget(self.availability_button)
        self.content.addLayout(row)
        self.views.currentIndexChanged.connect(self._update_choice)
        self.availability_button.clicked.connect(self._change_availability)
        self.show_progress({})

    def show_progress(self, progress: dict[str, Any]) -> None:
        ndg = progress.get("practice_ndg")
        page = progress.get("current_page")
        paused = progress.get("status") == "paused" or progress.get("process_state") == "paused"
        identity = f"NDG {ndg}" if ndg else "NDG da identificare"
        if paused:
            if progress.get("practice_number"):
                identity = f"Pratica {progress['practice_number']}"
            elif progress.get("coverage_ndg") or ndg:
                identity = f"NDG {progress.get('coverage_ndg') or ndg}"
            else:
                identity = "Processo"
        elif progress.get("context_changed"):
            identity = "Cambio di contesto · verifica della pratica"
        elif progress.get("new_selection"):
            identity = ("Numero pratica da verificare" if progress.get("verifying_previous")
                        else "Nuova selezione · pratica da identificare")
        elif progress.get("browsing"):
            identity = "Elenco Pratiche"
        elif progress.get("resumed_practice"):
            identity = f"Pratica {progress['resumed_practice']} ripresa · {identity}"
        elif progress.get("practice_number"):
            identity = f"Pratica {progress['practice_number']} · {identity}"
        if not paused and progress.get("previous_practice"):
            identity += f" · precedente {progress['previous_practice']}"
        if not paused and ndg and progress.get("identity_source") == "preceding":
            identity += " (dalla cattura precedente)"
        status = VIEW_STATUS_LABELS.get(progress.get("status"), "In pausa" if paused else "")
        self.current.setText(" · ".join(filter(None, (identity, page, status.lower()))))
        target = progress.get("next_page")
        action = progress.get("action") or ""
        if not progress:
            action = "Porta in primo piano la finestra PEF con la pratica aperta."
        self.next_step.setText(f"Prossima vista · {target}\n{action}".rstrip() if target else action)
        self.next_step.setVisible(bool(self.next_step.text()))
        number = progress.get("screen_practice_number")
        notes = []
        if number and progress.get("other_sessions"):
            notes.append(f"Pratica {number} presente anche in {', '.join(progress['other_sessions'])}")
        if number and progress.get("practice_missing"):
            notes.append(f"Per l'export completo mancano: {', '.join(progress['practice_missing'])}")
        self.practice_note.setText("\n".join(notes))
        self.practice_note.setVisible(bool(notes))
        coverage_ndg = progress.get("coverage_ndg") or ndg
        if progress and not coverage_ndg and self._ndg and not (
            progress.get("new_selection") or "decision_key" in progress
        ):
            self.view_count.setText(f"Viste ultimo NDG {self._ndg}")
            return
        decision_key = progress.get("decision_key", coverage_ndg)
        same_practice = decision_key == self._decision_key
        self._decision_key = decision_key
        previous = self.views.currentData() if same_practice else None
        self._ndg = coverage_ndg
        missing = progress.get("missing", [])
        if progress.get("browsing") and progress.get("practice_number"):
            self.view_count.setText(f"Viste pratica {progress['practice_number']}")
        elif coverage_ndg and not ndg:
            self.view_count.setText(f"Viste ultimo NDG {coverage_ndg}")
        else:
            waiting = 1 if progress.get("status") == "pending" and page in missing else 0
            captured = len(progress.get("captured", ()))
            self.view_count.setText(f"{captured} acquisite · {len(missing) - waiting} da acquisire"
                                    if ndg or progress.get("new_selection") else "Viste")
        choices = [(key, name) for key in _VIEW_GROUPS for name in progress.get(key, [])]
        skipped = frozenset(progress.get("skipped", ()))
        pending = page if progress.get("status") == "pending" else None
        if not same_practice or choices != self._choices or skipped != self._skipped or pending != self._pending_view:
            with QtCore.QSignalBlocker(self.views):
                self.views.clear()
                for index, (key, name) in enumerate(choices):
                    label = (VIEW_STATUS_LABELS["pending"] if name == pending
                             else "Saltata" if name in skipped else _VIEW_GROUPS[key])
                    self.views.addItem(f"{label} · {name}", (key, name))
                    if previous and previous[1] == name:
                        self.views.setCurrentIndex(index)
            self._choices = choices
            self._skipped = skipped
            self._pending_view = pending
        self.views.setEnabled(bool(self.views.count()))
        self.view_count.setVisible(bool(choices))
        self.views.setVisible(bool(choices))
        self._update_choice()

    def set_live(self, live: bool) -> None:
        self._live = live
        self._update_choice()

    def finish_capture(self) -> None:
        self.set_live(False)
        identity = f" · ultimo NDG {self._ndg}" if self._ndg else ""
        self.current.setText(f"Cattura terminata{identity}")
        self.next_step.setText("Le letture in coda proseguono. Verifica gli esiti in Dati estratti prima di esportare.")
        self.next_step.show()

    def _update_choice(self) -> None:
        choice = self.views.currentData()
        action = _ACTIONS.get(choice[0], "") if choice else ""
        editable = bool(self._live and self._decision_key and action)
        self.availability_button.setVisible(editable)
        self.availability_button.setEnabled(editable)
        self.availability_button.setText(action)
        self.availability_button.setToolTip(f"{action} · {choice[1]}" if editable else "")
        self.views.setToolTip(self.views.currentText())

    def _change_availability(self) -> None:
        choice = self.views.currentData()
        if self.availability_button.isEnabled() and self._decision_key and choice:
            if choice[0] == "captured":
                self.reopen_requested.emit(self._decision_key, choice[1])
            else:
                self.availability_requested.emit(self._decision_key, choice[1], choice[0] == "unavailable")
