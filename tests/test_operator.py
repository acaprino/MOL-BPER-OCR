"""The operator is declared at every start and before every capture, never reused automatically (ADR 0057)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6 import QtCore, QtWidgets

import local_extraction_client as lec
from config import AgentConfig
from operator_dialog import OperatorDialog
from operator_identity import Operator, normalize_operator_name, operator_from_text
from ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")


def test_spaces_in_the_operator_name_are_normalized() -> None:
    assert normalize_operator_name("  Mario \t  Rossi \n") == "Mario Rossi"


@pytest.mark.parametrize("text", ["", "   ", "Mario", "12 34", "x" * 60 + " " + "y" * 30])
def test_a_text_that_is_not_a_first_and_last_name_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        operator_from_text(text)


def test_the_windows_account_is_recorded_beside_the_declared_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USERNAME", "mrossi")
    monkeypatch.setenv("USERDOMAIN", "BANCA")

    assert operator_from_text("Mario Rossi") == Operator("Mario Rossi", "BANCA\\mrossi")


def test_the_operator_dialog_starts_empty_without_suggestions(qapp: QtWidgets.QApplication) -> None:
    dialog = OperatorDialog()

    assert dialog.windowTitle() == "EdgeAgent · Operatore"
    assert dialog.name_edit.text() == ""
    assert dialog.name_edit.completer() is None


def test_the_operator_dialog_keeps_asking_until_a_full_name_is_typed(qapp: QtWidgets.QApplication) -> None:
    dialog = OperatorDialog()
    dialog.name_edit.setText("Mario")

    dialog.confirm_button.click()

    assert dialog.result() != QtWidgets.QDialog.DialogCode.Accepted
    assert dialog.operator is None
    assert dialog.error_label.text()


class _Prompt:
    def __init__(self, *answers: Operator | None) -> None:
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, _parent: QtWidgets.QWidget, **_options: object) -> Operator | None:
        self.calls += 1
        return self.answers.pop(0)


@pytest.fixture
def capture_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    from ui.capture_tab import CaptureTab

    calls: list[str] = []
    monkeypatch.setattr(CaptureTab, "start_capture", lambda self, **_kwargs: calls.append("start"))
    monkeypatch.setattr(CaptureTab, "is_running", lambda self: False)
    return calls


def _window(tmp_path: Path, prompt: _Prompt, operator: Operator | None) -> Iterator[MainWindow]:
    client = lec.LocalExtractionClient(pipeline=object(), operator=operator, require_operator=True)
    win = MainWindow(AgentConfig(config_path=tmp_path / "config.ini"), extraction_client=client,
                     operator=operator, operator_prompt=prompt)
    yield win
    client.shutdown()


def test_the_name_typed_at_launch_starts_the_first_capture_without_asking_again(
    qapp: QtWidgets.QApplication, tmp_path: Path, capture_calls: list[str],
) -> None:
    prompt = _Prompt()
    for win in _window(tmp_path, prompt, Operator("Mario Rossi", "BANCA\\mrossi")):
        win.auto_start_capture()

        assert capture_calls == ["start"]
        assert prompt.calls == 0


def test_each_new_capture_asks_the_operator_again(
    qapp: QtWidgets.QApplication, tmp_path: Path, capture_calls: list[str],
) -> None:
    prompt = _Prompt(Operator("Giulia Verdi", "BANCA\\gverdi"))
    for win in _window(tmp_path, prompt, Operator("Mario Rossi", "BANCA\\mrossi")):
        win._toggle_capture()
        win._toggle_capture()

        assert (prompt.calls, len(capture_calls)) == (1, 2)
        assert win.operator.name == "Giulia Verdi"
        assert "Giulia Verdi" in win.header.operator_label.text()


def test_a_capture_does_not_start_when_the_operator_is_not_given(
    qapp: QtWidgets.QApplication, tmp_path: Path, capture_calls: list[str],
) -> None:
    prompt = _Prompt(None)
    for win in _window(tmp_path, prompt, None):
        win._toggle_capture()

        assert capture_calls == []


def test_change_operator_signs_the_next_actions_with_the_new_name(
    qapp: QtWidgets.QApplication, tmp_path: Path, capture_calls: list[str],
) -> None:
    prompt = _Prompt(Operator("Giulia Verdi", "BANCA\\gverdi"))
    for win in _window(tmp_path, prompt, Operator("Mario Rossi", "BANCA\\mrossi")):
        win.header.operator_button.click()

        assert win.extraction_client.operator.name == "Giulia Verdi"


def test_a_relaunch_without_a_name_clears_the_operator(
    qapp: QtWidgets.QApplication, tmp_path: Path, capture_calls: list[str],
) -> None:
    prompt = _Prompt(None)
    for win in _window(tmp_path, prompt, Operator("Mario Rossi", "BANCA\\mrossi")):
        win.reconfirm_operator()

        assert win.operator is None
        assert win.header.operator_label.text() == "Operatore: non indicato"
