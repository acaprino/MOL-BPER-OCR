"""The operator in the main window: header, «Cambia operatore», a name for every capture (ADR 0057).

A real LocalExtractionClient; the capture worker (it would grab the screen) and the
operator dialog (the operator's answer) are faked.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PyQt6 import QtCore, QtWidgets

import local_extraction_client as lec
import operator_dialog
from config import AgentConfig
import ui.capture_tab as capture_tab_module
from ui.main_window import MainWindow
from test_main_window import FakeWorker
from test_practice_export import NOTES, OPERATOR, PracticeReader, capture


class Answers:
    """The names the operator types, in order; None is «Annulla»."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.queue: list[str | None] = []
        self.asked = 0
        monkeypatch.setattr(operator_dialog, "ask_operator_name", self._answer)

    def _answer(self, *_args: Any, **_kwargs: Any) -> str | None:
        self.asked += 1
        return self.queue.pop(0) if self.queue else None


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> Answers:
    return Answers(monkeypatch)


@pytest.fixture
def reader() -> Iterator[PracticeReader]:
    held = PracticeReader()
    yield held
    held.release.set()


@pytest.fixture
def client(qapp: QtWidgets.QApplication, tmp_path: Path, isolated_edge_backup: Path,
           reader: PracticeReader) -> Iterator[lec.LocalExtractionClient]:
    opened = lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "recovery", operator=OPERATOR)
    yield opened
    opened.shutdown()


@pytest.fixture
def window(client: lec.LocalExtractionClient, tmp_path: Path,
           monkeypatch: pytest.MonkeyPatch) -> Iterator[MainWindow]:
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    config = AgentConfig(config_path=tmp_path / "config.ini")
    config.show_capture_border = False
    win = MainWindow(config, extraction_client=client)
    yield win
    if win.capture_tab.is_running():
        win.capture_tab.stop_capture()
    win.hide()


def _toggle(win: MainWindow) -> None:
    win.header.toggle_button.click()


# ============================================================
# Header
# ============================================================


def test_header_shows_operator(window: MainWindow) -> None:
    assert window.header.operator_label.text() == f"Operatore: {OPERATOR}"


def test_header_shows_unrecorded_operator(qapp: QtWidgets.QApplication, tmp_path: Path,
                                          isolated_edge_backup: Path) -> None:
    client = lec.LocalExtractionClient(pipeline=PracticeReader())
    try:
        win = MainWindow(AgentConfig(config_path=tmp_path / "config.ini"), extraction_client=client)
        assert win.header.operator_label.text() == "Operatore: non registrato"
    finally:
        client.shutdown()


def test_window_without_client_needs_an_operator(qapp: QtWidgets.QApplication, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="operatore"):
        MainWindow(AgentConfig(config_path=tmp_path / "config.ini"))


def test_change_operator_signs_the_next_events(window: MainWindow, answers: Answers,
                                               client: lec.LocalExtractionClient) -> None:
    answers.queue = ["Anna  Bianchi"]

    window.header.operator_button.click()

    assert (client.operator, window.header.operator_label.text()) == ("Anna Bianchi", "Operatore: Anna Bianchi")


def test_cancelled_change_keeps_the_operator(window: MainWindow, answers: Answers,
                                             client: lec.LocalExtractionClient) -> None:
    window.header.operator_button.click()

    assert client.operator == OPERATOR


# ============================================================
# A name for every capture
# ============================================================


def test_first_capture_uses_the_launch_name(window: MainWindow, answers: Answers) -> None:
    _toggle(window)

    assert (window.capture_tab.is_running(), answers.asked) == (True, 0)


def test_next_capture_asks_the_name_again(window: MainWindow, answers: Answers,
                                          client: lec.LocalExtractionClient) -> None:
    _toggle(window)
    _toggle(window)
    answers.queue = ["Anna Bianchi"]

    _toggle(window)

    assert (window.capture_tab.is_running(), answers.asked, client.operator) == (True, 1, "Anna Bianchi")


def test_capture_does_not_start_without_a_name(window: MainWindow, answers: Answers) -> None:
    _toggle(window)
    _toggle(window)

    _toggle(window)

    assert (window.capture_tab.is_running(), answers.asked) == (False, 1)


def test_relaunch_asks_who_is_working(window: MainWindow, answers: Answers, client: lec.LocalExtractionClient) -> None:
    answers.queue = ["Anna Bianchi"]

    window.handle_relaunch()

    assert client.operator == "Anna Bianchi"


def test_relaunch_without_a_name_stops_the_capture(window: MainWindow, answers: Answers,
                                                   client: lec.LocalExtractionClient) -> None:
    _toggle(window)

    window.handle_relaunch()

    assert (window.capture_tab.is_running(), client.operator) == (False, None)


def test_relaunch_without_a_name_locks_the_pages(window: MainWindow, answers: Answers) -> None:
    window.handle_relaunch()

    assert not window.stack.isEnabled()


def test_relaunch_without_a_name_says_the_operator_is_not_given(window: MainWindow, answers: Answers) -> None:
    window.handle_relaunch()

    assert (window.header.operator_label.text(), window.operator_notice.isHidden()) == (
        "Operatore: non indicato", False)


def test_naming_the_operator_unlocks_the_pages(window: MainWindow, answers: Answers) -> None:
    window.handle_relaunch()
    answers.queue = ["Anna Bianchi"]

    window.header.operator_button.click()

    assert (window.stack.isEnabled(), window.operator_notice.isHidden()) == (True, True)


def test_tray_export_does_not_start_without_a_name(window: MainWindow, answers: Answers,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[bool] = []
    monkeypatch.setattr(window.capture_tab, "_on_export_excel", lambda: started.append(True))
    window.handle_relaunch()

    window._export_from_tray()

    assert started == []


def test_session_records_the_windows_account(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))

    [session] = client.practice_sessions("31")

    assert session.ref.account


# ============================================================
# Capture session, export button and closing
# ============================================================


def test_capture_start_sets_data_tab_capture_job(window: MainWindow) -> None:
    _toggle(window)

    assert window.data_tab.job_combo.currentData() == window.capture_tab.get_current_job_id() is not None


def test_capture_export_button_names_guided_practice(window: MainWindow, client: lec.LocalExtractionClient,
                                                     reader: PracticeReader) -> None:
    _toggle(window)
    capture(client, reader, window.capture_tab.get_current_job_id(), (NOTES,))
    window.capture_tab._update_export_controls()

    assert window.capture_tab.export_button.text() == "Esporta pratica 31"


def test_close_warning_lists_unexported_practices(window: MainWindow, client: lec.LocalExtractionClient,
                                                  reader: PracticeReader, monkeypatch: pytest.MonkeyPatch) -> None:
    capture(client, reader, client.start_job(), (NOTES,))
    asked: list[list[str]] = []
    monkeypatch.setattr(window, "_ask_leave_unexported", lambda labels, pending: asked.append(labels) or False)
    window._quit_requested = True

    window.close()

    assert asked == [["Pratica 31"]]


# ============================================================
# Guide card
# ============================================================


def test_guide_lists_other_sessions(window: MainWindow) -> None:
    card = window.capture_tab.navigation_card

    card.show_progress({"screen_practice_number": "31", "other_sessions": ["Sessione 1 · 09/12/2026 09:14"]})

    assert card.practice_note.text() == "Pratica 31 presente anche in Sessione 1 · 09/12/2026 09:14"


def test_guide_lists_missing_views_for_complete_export(window: MainWindow) -> None:
    card = window.capture_tab.navigation_card

    card.show_progress({"screen_practice_number": "31", "practice_missing": ["Gestione Fidi"]})

    assert card.practice_note.text() == "Per l'export completo mancano: Gestione Fidi"
