"""«EdgeAgent · Operatore»: asked at every launch and capture, never prefilled (ADR 0057)."""

from __future__ import annotations

import pytest
from PyQt6 import QtCore, QtWidgets

from operator_dialog import TITLE, OperatorDialog


@pytest.fixture
def dialog(qapp: QtWidgets.QApplication) -> OperatorDialog:
    return OperatorDialog()


def test_dialog_has_its_title(dialog: OperatorDialog) -> None:
    assert dialog.windowTitle() == TITLE == "EdgeAgent · Operatore"


@pytest.mark.parametrize("typed", ["", "   ", "123", "x" * 81])
def test_start_button_disabled_until_valid_name(dialog: OperatorDialog, typed: str) -> None:
    dialog.name_edit.setText(typed)

    assert not dialog.start_button.isEnabled()


def test_start_button_enabled_for_a_name(dialog: OperatorDialog) -> None:
    dialog.name_edit.setText("Mario Rossi")

    assert dialog.start_button.isEnabled()


def test_hint_explains_an_invalid_name(dialog: OperatorDialog) -> None:
    dialog.name_edit.setText("123")

    assert not dialog.hint.isHidden()
    assert dialog.hint.text() == "Inserisci nome e cognome (almeno una lettera, al massimo 80 caratteri)."


def test_dialog_returns_trimmed_name(dialog: OperatorDialog) -> None:
    dialog.name_edit.setText("  Mario  Rossi ")

    dialog.start_button.click()

    assert (dialog.result(), dialog.operator) == (QtWidgets.QDialog.DialogCode.Accepted, "Mario Rossi")


def test_dialog_cancel_returns_none(dialog: OperatorDialog) -> None:
    dialog.name_edit.setText("Mario Rossi")

    dialog.exit_button.click()

    assert (dialog.result(), dialog.operator) == (QtWidgets.QDialog.DialogCode.Rejected, None)


def test_dialog_is_never_prefilled(qapp: QtWidgets.QApplication) -> None:
    first = OperatorDialog()
    first.name_edit.setText("Mario Rossi")
    first.start_button.click()

    second = OperatorDialog()

    assert (second.name_edit.text(), second.name_edit.completer()) == ("", None)


def test_exit_button_reads_esci(dialog: OperatorDialog) -> None:
    assert (dialog.start_button.text(), dialog.exit_button.text()) == ("Inizia", "Esci")


def test_ask_operator_name_returns_what_was_typed(qapp: QtWidgets.QApplication,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    import operator_dialog

    real = operator_dialog.__dict__["_ask_operator_name"]

    def answer() -> None:
        dialog = next(widget for widget in QtWidgets.QApplication.topLevelWidgets()
                      if isinstance(widget, OperatorDialog) and widget.isVisible())
        dialog.name_edit.setText("Anna Bianchi")
        dialog.start_button.click()

    QtCore.QTimer.singleShot(0, answer)

    assert real() == "Anna Bianchi"
