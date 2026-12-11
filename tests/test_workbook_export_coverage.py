"""Export a numbered practice from the GUI: coverage, decisions and the versioned file (ADR 0056, 0057).

Supersedes the session preview of ADR 0052/0055: a numbered practice leaves the session workbook and is
exported alone, complete or, with a reason, partial.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from openpyxl import load_workbook
from PyQt6 import QtWidgets
from PyQt6.QtTest import QTest

from practice_versioning_fixture import NOTES, SUBJECTS, NoteReader, capture, client
from ui.practice_dialogs import PracticeExportDialog, PracticeHistoryDialog
from ui.workbook_export import WorkbookExport

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")


def _two_practices_on_one_ndg() -> tuple[object, str]:
    agent = client(NoteReader())
    job = agent.start_job()
    capture(agent, job, 10031, SUBJECTS, "selection")
    capture(agent, job, 10042, SUBJECTS, "selection")
    capture(agent, job, 10042, NOTES, "detail")
    return agent, job


def _views(dialog: PracticeExportDialog) -> list[str]:
    return [dialog.views_list.item(row).text() for row in range(dialog.views_list.count())]


def test_the_dialog_lists_the_missing_views_of_the_chosen_practice(qapp: QtWidgets.QApplication) -> None:
    agent, job = _two_practices_on_one_ndg()
    try:
        dialog = PracticeExportDialog(agent, job, preferred="10042")
        assert NOTES not in _views(dialog) and "Gestione Fidi e Garanzie" in _views(dialog)

        dialog.target_combo.setCurrentIndex(dialog.target_combo.findData("10031"))

        assert NOTES in _views(dialog)
    finally:
        agent.shutdown()


def test_the_complete_export_is_disabled_while_the_practice_misses_views(qapp: QtWidgets.QApplication) -> None:
    agent, job = _two_practices_on_one_ndg()
    try:
        dialog = PracticeExportDialog(agent, job, preferred="10031")

        assert not dialog.complete_button.isEnabled()
        assert "Vista obbligatoria da acquisire: Note da Richiesta." in dialog.status_label.text()
    finally:
        agent.shutdown()


def test_a_view_declared_unavailable_in_the_dialog_needs_a_reason(qapp: QtWidgets.QApplication) -> None:
    agent, job = _two_practices_on_one_ndg()
    try:
        reasons = iter(["", "La banca non mostra la vista"])
        dialog = PracticeExportDialog(agent, job, preferred="10042",
                                      reason_prompt=lambda *_args: next(reasons))
        dialog.views_list.setCurrentRow(0)
        view = dialog.views_list.currentItem().text()

        dialog.unavailable_button.click()
        assert view in _views(dialog)
        dialog.unavailable_button.click()

        assert view not in _views(dialog)
        [entry] = [entry for entry in agent.practice_history("10042") if entry.kind == "vista_non_disponibile"]
        assert (entry.data["view"], entry.data["reason"], entry.operator) == (
            view, "La banca non mostra la vista", "Mario Rossi")
    finally:
        agent.shutdown()


def test_a_session_excluded_in_the_dialog_can_be_readmitted(qapp: QtWidgets.QApplication) -> None:
    agent, job = _two_practices_on_one_ndg()
    try:
        dialog = PracticeExportDialog(agent, job, preferred="10042", reason_prompt=lambda *_args: "NDG diverso")
        dialog.sessions_table.selectRow(0)

        dialog.exclude_button.click()
        assert dialog.sessions_table.item(0, 1).text() == "Esclusa · NDG diverso"
        dialog.sessions_table.selectRow(0)
        dialog.readmit_button.click()

        assert dialog.sessions_table.item(0, 1).text() == "Inclusa"
    finally:
        agent.shutdown()


def test_a_partial_export_from_the_gui_writes_the_versioned_file(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent, job = _two_practices_on_one_ndg()
    owner = QtWidgets.QWidget()
    export = WorkbookExport(agent, owner)
    saved: list[bool] = []
    export.settled.connect(saved.append)

    def choose(client: object, session: str, parent: QtWidgets.QWidget, preferred: str | None) -> PracticeExportDialog:
        dialog = PracticeExportDialog(client, session, parent, preferred,
                                      reason_prompt=lambda *_args: "Fidi in caricamento")
        dialog.partial_button.click()
        return dialog

    export.practice_dialog = choose
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *_args: str(tmp_path))
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *_args: None)
    try:
        export.start(owner, job, preferred_practice="10031")
        deadline = time.monotonic() + 5
        while not saved and time.monotonic() < deadline:
            QTest.qWait(10)

        assert saved == [True]
        book = load_workbook(tmp_path / "pratica-10031_v1.xlsx", read_only=True)
        try:
            status = [[cell for cell in row if cell is not None] for row in book["Stato export"].values]
        finally:
            book.close()
        [row] = [row for row in status if row and row[0] == "10031"]
        assert NOTES in row[1] and "Gestione Fidi e Garanzie" in row[1]
        assert ["Motivo dell'export parziale", "Fidi in caricamento"] in status
    finally:
        agent.shutdown()


def test_the_history_window_is_read_only(qapp: QtWidgets.QApplication) -> None:
    agent, job = _two_practices_on_one_ndg()
    try:
        dialog = PracticeHistoryDialog(agent, "10042")

        assert dialog.table.rowCount() == len(agent.practice_history("10042")) == 2
        assert dialog.table.item(0, 1).text() == "Acquisizione"
        assert dialog.table.editTriggers() == QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers
    finally:
        agent.shutdown()
