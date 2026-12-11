"""«EdgeAgent · Operatore»: the name asked at each start and before each capture (ADR 0057).

Top-level and free of `ui` and `extraction` imports, like theme.py: edge_agent.main() shows it
after the preflight and before importing ui.main_window. The field always starts empty and has
no completer: a name is never reused automatically.
"""

from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from operator_identity import Operator, operator_from_text

TITLE = "EdgeAgent · Operatore"


class OperatorDialog(QtWidgets.QDialog):
    def __init__(self, parent: QtWidgets.QWidget | None = None, *, exit_label: str = "Esci",
                 message: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setModal(True)
        self.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, True)
        self.operator: Operator | None = None

        layout = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel(message or "Indica nome e cognome di chi lavora ora sulla postazione. "
                                            "Il nome viene registrato su acquisizioni, correzioni, decisioni ed export.",
                                 self)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        label = QtWidgets.QLabel("Nome e cognome", self)
        self.name_edit = QtWidgets.QLineEdit(self)
        self.name_edit.setAccessibleName("Nome e cognome dell'operatore")
        self.name_edit.setCompleter(None)
        self.name_edit.setMaxLength(120)
        label.setBuddy(self.name_edit)
        layout.addWidget(label)
        layout.addWidget(self.name_edit)
        self.error_label = QtWidgets.QLabel(self)
        self.error_label.setProperty("muted", True)
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)

        buttons = QtWidgets.QDialogButtonBox(self)
        self.confirm_button = buttons.addButton("Conferma", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        self.exit_button = buttons.addButton(exit_label, QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        self.confirm_button.setDefault(True)
        self.confirm_button.clicked.connect(self._confirm)
        self.exit_button.clicked.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(420, self.sizeHint().height())

    def _confirm(self) -> None:
        try:
            self.operator = operator_from_text(self.name_edit.text())
        except ValueError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            self.name_edit.setFocus()
            return
        self.accept()


def ask_operator(parent: QtWidgets.QWidget | None = None, *, exit_label: str = "Esci",
                 message: str = "") -> Operator | None:
    """The operator typed now, or None when the operator chose to leave."""
    dialog = OperatorDialog(parent, exit_label=exit_label, message=message)
    dialog.raise_()
    dialog.activateWindow()
    return dialog.operator if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted else None
