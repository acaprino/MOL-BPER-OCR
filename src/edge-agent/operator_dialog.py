"""«EdgeAgent · Operatore»: who works at the workstation, asked at every launch and capture (ADR 0057).

The field always starts empty and has no completer: a name is never proposed again
automatically. «Esci» returns None, and the caller decides what leaving means (quit the
app at launch, no capture before a capture).
"""

from __future__ import annotations

from typing import Optional

from PyQt6 import QtCore, QtWidgets

from operator_identity import clean_operator_name

TITLE = "EdgeAgent · Operatore"
QUESTION = "Chi sta lavorando su questa postazione?"
INVALID_HINT = "Inserisci nome e cognome (almeno una lettera, al massimo 80 caratteri)."


class OperatorDialog(QtWidgets.QDialog):
    def __init__(self, parent: Optional[QtWidgets.QWidget] = None, *, start_label: str = "Inizia",
                 exit_label: str = "Esci") -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, True)
        self.operator: Optional[str] = None

        layout = QtWidgets.QVBoxLayout(self)
        question = QtWidgets.QLabel(QUESTION, self)
        question.setWordWrap(True)
        layout.addWidget(question)
        self.name_edit = QtWidgets.QLineEdit(self)
        self.name_edit.setPlaceholderText("Nome e cognome")
        self.name_edit.setAccessibleName("Nome e cognome dell'operatore")
        self.name_edit.setCompleter(None)
        question.setBuddy(self.name_edit)
        layout.addWidget(self.name_edit)
        self.hint = QtWidgets.QLabel(INVALID_HINT, self)
        self.hint.setProperty("muted", True)
        self.hint.setWordWrap(True)
        self.hint.hide()
        layout.addWidget(self.hint)

        buttons = QtWidgets.QDialogButtonBox(self)
        self.start_button = buttons.addButton(start_label, QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        self.exit_button = buttons.addButton(exit_label, QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        self.start_button.setDefault(True)
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self._start)
        self.exit_button.clicked.connect(self.reject)
        layout.addWidget(buttons)
        self.name_edit.textChanged.connect(self._validate)
        self.resize(420, self.sizeHint().height())

    def _validate(self, text: str) -> None:
        try:
            clean_operator_name(text)
        except ValueError:
            self.start_button.setEnabled(False)
            self.hint.setVisible(bool(text))
        else:
            self.start_button.setEnabled(True)
            self.hint.hide()

    def _start(self) -> None:
        try:
            self.operator = clean_operator_name(self.name_edit.text())
        except ValueError:
            return
        self.accept()

    @QtCore.pyqtSlot()
    def bring_to_front(self) -> None:
        """A second launch of the app raises the question instead of opening another window."""
        self.show()
        self.raise_()
        self.activateWindow()


def _ask_operator_name(parent: Optional[QtWidgets.QWidget] = None, *,
                      activation_signal: Optional[QtCore.pyqtBoundSignal] = None,
                      start_label: str = "Inizia", exit_label: str = "Esci") -> Optional[str]:
    """The operator typed now, cleaned, or None when the operator chose «Esci»."""
    dialog = OperatorDialog(parent, start_label=start_label, exit_label=exit_label)
    if activation_signal is not None:
        activation_signal.connect(dialog.bring_to_front)
    try:
        dialog.bring_to_front()
        accepted = dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
    finally:
        if activation_signal is not None:
            activation_signal.disconnect(dialog.bring_to_front)
    return dialog.operator if accepted else None


# The name callers use: tests answer the question by replacing it (tests/conftest.py).
ask_operator_name = _ask_operator_name
