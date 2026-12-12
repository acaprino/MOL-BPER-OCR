"""Dati estratti on PEF practices: «Esporta pratica N», «Storico versioni», the capture banner (ADR 0056, 0057).

A real LocalExtractionClient on a real encrypted store; only the OCR reader and the
history dialog's modal loop are faked.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image
from PyQt6 import QtCore, QtWidgets

import local_extraction_client as lec
from test_practice_export import LEGACY_PAGE, NOTES, NUMBER, OPERATOR, PracticeReader, capture
from ui.data_table_tab import DataTableTab
from ui.version_history import VersionHistoryDialog

_FIRST_DATA_ROW = 1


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
def tab(client: lec.LocalExtractionClient) -> DataTableTab:
    return DataTableTab(extraction_client=client)


def _shown(tab: DataTableTab, job: str, qapp: QtWidgets.QApplication) -> None:
    tab.set_job_id(job)
    qapp.processEvents()


def _select_row(tab: DataTableTab, offset: int) -> None:
    tab.table.setCurrentCell(_FIRST_DATA_ROW + offset, 3)


def _legacy_session(client: lec.LocalExtractionClient, qapp: QtWidgets.QApplication) -> str:
    """A session read before PEF numbers: its only row has an NDG and no practice number."""
    job = client.start_job()
    client.ingest_frame(job, Image.new("L", (4, 4)), page_type=LEGACY_PAGE)
    deadline = time.monotonic() + 5
    while not client.get_results(job) and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    return job


# ============================================================
# Export button and summary
# ============================================================


def test_export_button_names_the_selected_practice(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                   reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))
    _shown(tab, job, qapp)

    _select_row(tab, 0)

    assert tab.export_button.text() == "Esporta pratica 31"


def test_history_button_is_shown_for_a_practice(tab: DataTableTab, client: lec.LocalExtractionClient,
                                               reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))
    _shown(tab, job, qapp)

    _select_row(tab, 0)

    assert not tab.history_button.isHidden()


def test_practice_summary_names_missing_views(tab: DataTableTab, client: lec.LocalExtractionClient,
                                             reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))
    _shown(tab, job, qapp)

    _select_row(tab, 0)

    assert tab.export_summary.text() == "Pratica 31 · mancano 3 viste obbligatorie"


def test_legacy_rows_keep_session_export_button(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                qapp: QtWidgets.QApplication) -> None:
    job = _legacy_session(client, qapp)
    _shown(tab, job, qapp)

    _select_row(tab, 0)

    assert (tab.export_button.text(), tab.history_button.isHidden()) == ("Esporta Excel", True)


def test_summary_lists_the_other_sessions_of_the_practice(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                          reader: PracticeReader,
                                                          qapp: QtWidgets.QApplication) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, second, (NOTES,))
    _shown(tab, second, qapp)

    _select_row(tab, 0)

    assert tab.export_summary.text().endswith(f"presente anche in {client.session_label(first)}")


# ============================================================
# Excluded sessions
# ============================================================


def test_excluded_session_cells_are_read_only(tab: DataTableTab, client: lec.LocalExtractionClient,
                                              reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ndg="123")
    capture(client, reader, second, (), ndg="456")
    client.exclude_practice_session(NUMBER, second, "Cliente sbagliato")
    _shown(tab, second, qapp)
    tipo = [column.schema_key for column in tab._columns].index("tipo")

    item = tab.table.item(_FIRST_DATA_ROW, tipo)

    assert not item.flags() & QtCore.Qt.ItemFlag.ItemIsEditable
    assert item.toolTip() == "Sessione esclusa dalla pratica 31: Cliente sbagliato"


def test_editing_an_excluded_session_cell_commits_nothing(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                          reader: PracticeReader,
                                                          qapp: QtWidgets.QApplication) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ndg="123")
    capture(client, reader, second, (), ndg="456")
    client.exclude_practice_session(NUMBER, second, "Cliente sbagliato")
    _shown(tab, second, qapp)
    tipo = [column.schema_key for column in tab._columns].index("tipo")

    tab.table.item(_FIRST_DATA_ROW, tipo).setText("Mutuo corretto")
    qapp.processEvents()

    assert client.practice_history(NUMBER).corrections == ()


# ============================================================
# The capture session
# ============================================================


def test_capture_start_resets_explicit_session_choice(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                      reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    first, third = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    _shown(tab, first, qapp)

    tab.set_capture_job(third)

    assert tab.job_combo.currentData() == third


def test_banner_appears_when_viewing_another_session(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                     reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    first, capture_job = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, capture_job, (NOTES,))
    tab.set_capture_job(capture_job)

    _shown(tab, first, qapp)

    assert tab.capture_banner_label.text() == (
        f"Stai consultando la {client.session_label(first)}. "
        f"La cattura in corso scrive nella {client.session_label(capture_job)}.")


def test_banner_button_shows_capture_session(tab: DataTableTab, client: lec.LocalExtractionClient,
                                             reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    first, capture_job = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, capture_job, (NOTES,))
    tab.set_capture_job(capture_job)
    _shown(tab, first, qapp)

    tab.capture_banner_button.click()

    assert (tab.job_combo.currentData(), tab.capture_banner.isHidden()) == (capture_job, True)


def test_banner_hides_when_the_capture_stops(tab: DataTableTab, client: lec.LocalExtractionClient,
                                             reader: PracticeReader, qapp: QtWidgets.QApplication) -> None:
    first, capture_job = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    tab.set_capture_job(capture_job)
    _shown(tab, first, qapp)

    tab.set_capture_job(None)

    assert tab.capture_banner.isHidden()


# ============================================================
# Storico versioni
# ============================================================


def test_history_button_opens_the_selected_practice(tab: DataTableTab, client: lec.LocalExtractionClient,
                                                    reader: PracticeReader, qapp: QtWidgets.QApplication,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))
    _shown(tab, job, qapp)
    _select_row(tab, 0)
    opened: list[str] = []
    monkeypatch.setattr(VersionHistoryDialog, "exec", lambda dialog: opened.append(dialog.windowTitle()) or 0)

    tab.history_button.click()

    assert opened == ["Storico versioni · Pratica 31"]


def test_history_dialog_lists_every_tab(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    capture(client, reader, client.start_job(), (NOTES,))

    dialog = VersionHistoryDialog(client, NUMBER)

    assert [dialog.tabs.tabText(index) for index in range(dialog.tabs.count())] == [
        "Export", "Acquisizioni", "Correzioni", "Decisioni ed esclusioni", "Sessioni"]


def test_history_dialog_close_button_is_in_italian(client: lec.LocalExtractionClient,
                                                 reader: PracticeReader) -> None:
    capture(client, reader, client.start_job(), (NOTES,))

    dialog = VersionHistoryDialog(client, NUMBER)

    assert [button.text() for button in dialog.findChildren(QtWidgets.QPushButton)] == ["Chiudi"]


def test_history_dialog_is_read_only(client: lec.LocalExtractionClient, reader: PracticeReader,
                                     tmp_path: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
    client.export_practice(NUMBER, tmp_path)

    dialog = VersionHistoryDialog(client, NUMBER)

    items = [table.item(row, col) for table in dialog.tables
             for row in range(table.rowCount()) for col in range(table.columnCount())]
    assert items and not any(item.flags() & QtCore.Qt.ItemFlag.ItemIsEditable for item in items if item)


def test_history_dialog_lists_the_exported_version(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                   tmp_path: Path) -> None:
    capture(client, reader, client.start_job())
    client.export_practice(NUMBER, tmp_path)

    dialog = VersionHistoryDialog(client, NUMBER)

    export = dialog.tables[0]
    cells = [export.item(0, col).text() for col in range(export.columnCount())]
    assert "pratica-31_v1.xlsx" in cells and "scritta" in cells
