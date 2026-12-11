"""The «Esporta pratica N» flow of the GUI: refusal, what unblocks it, the versioned file (ADR 0056, 0057).

A real LocalExtractionClient on a real encrypted store; only the OCR reader, the Qt
dialogs (the operator's boundary) and, where named, the store's disk commit are faked.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PyQt6 import QtCore, QtWidgets
from PyQt6.QtTest import QTest

import local_extraction_client as lec
from recovery_store import RecoveryStore
from test_practice_export import (
    CREDIT, NOTES, NUMBER, OPERATOR, SEARCH, SEARCH_WIDE, PracticeReader, capture,
)
from ui.workbook_export import WorkbookExport


class Dialogs:
    """Records every dialog of the export and answers the blocked-export box with a scripted button."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
        self.boxes: list[tuple[str, list[str]]] = []
        self.answers: list[str] = []
        self.folders: list[str] = []
        self.messages: list[tuple[str, str, str]] = []
        self.folder = folder
        original_exec = QtWidgets.QMessageBox.exec

        def scripted(box: QtWidgets.QMessageBox) -> int:
            labels = [button.text() for button in box.buttons()]
            self.boxes.append((f"{box.text()}\n{box.informativeText()}", labels))
            wanted = self.answers.pop(0) if self.answers else "Chiudi"
            [button] = [button for button in box.buttons() if button.text().startswith(wanted)]
            QtCore.QTimer.singleShot(0, button.click)
            return original_exec(box)

        def folder_dialog(_owner: QtWidgets.QWidget, title: str, _start: str = "") -> str:
            self.folders.append(title)
            return str(self.folder)

        def recorder(kind: str) -> Callable[..., None]:
            return lambda _owner, title, text, *_rest: self.messages.append((kind, title, text))

        monkeypatch.setattr(QtWidgets.QMessageBox, "exec", scripted)
        monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", folder_dialog)
        for kind in ("information", "warning", "critical"):
            monkeypatch.setattr(QtWidgets.QMessageBox, kind, recorder(kind))


class Harness:
    def __init__(self, client: lec.LocalExtractionClient, reader: PracticeReader, dialogs: Dialogs) -> None:
        self.client, self.reader, self.dialogs = client, reader, dialogs
        self.owner = QtWidgets.QWidget()
        self.export = WorkbookExport(client, self.owner)
        self.reasons: list[tuple[str, str]] = []
        self.export.reason_prompt = self._reason
        self.settled: list[bool] = []
        self.export.settled.connect(self.settled.append)

    def _reason(self, _owner: QtWidgets.QWidget, title: str, label: str) -> str:
        self.reasons.append((title, label))
        return "Motivo indicato dal test"

    def run(self, number: str = NUMBER) -> None:
        """Start the export and wait until the file is written or the operator gives up."""
        self.export.start_practice(self.owner, number)
        deadline = time.monotonic() + 10
        while self.export.busy and time.monotonic() < deadline:
            QTest.qWait(10)
        assert not self.export.busy


def _full_disk(self: RecoveryStore, changes: Any) -> None:
    raise OSError("disco pieno")


@pytest.fixture
def out(tmp_path: Path) -> Path:
    directory = tmp_path / "consegna"
    directory.mkdir()
    return directory


@pytest.fixture
def harness(qapp: QtWidgets.QApplication, tmp_path: Path, isolated_edge_backup: Path, out: Path,
            monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    reader = PracticeReader()
    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "recovery", operator=OPERATOR)
    try:
        yield Harness(client, reader, Dialogs(monkeypatch, out))
    finally:
        reader.release.set()
        client.shutdown()


# ============================================================
# Refusal and what unblocks it
# ============================================================


def test_incomplete_practice_is_refused_with_its_missing_views(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))

    harness.run()

    [(text, _)] = harness.dialogs.boxes
    assert "La pratica 31 non può essere esportata come completa:" in text
    assert "Viste obbligatorie da acquisire:" in text
    assert harness.dialogs.folders == [] and list(out.iterdir()) == []


def test_refusal_offers_one_declaration_per_missing_view(harness: Harness) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES, SEARCH, SEARCH_WIDE))

    harness.run()

    [(_, labels)] = harness.dialogs.boxes
    assert [label for label in labels if label.startswith("Vista non disponibile")] == [
        f"Vista non disponibile: {CREDIT}…"]


def test_declaring_a_view_unavailable_with_a_reason_unblocks_the_export(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES, SEARCH, SEARCH_WIDE))
    harness.dialogs.answers = ["Vista non disponibile"]

    harness.run()

    assert harness.reasons[0][0] == "Vista non disponibile"
    assert harness.dialogs.folders == ["Cartella per pratica-31_v1.xlsx"]
    assert (out / "pratica-31_v1.xlsx").is_file()


def test_conflict_dialog_offers_session_exclusion(harness: Harness, out: Path) -> None:
    client = harness.client
    capture(client, harness.reader, client.start_job(), ndg="123")
    second = client.start_job()
    capture(client, harness.reader, second, (), ndg="456")
    harness.dialogs.answers = ["Escludi Sessione 2"]

    harness.run()

    assert harness.reasons == [("Motivo dell'esclusione", "Perché la Sessione 2 non appartiene alla pratica 31?")]
    assert [ref.job for ref, _ in client.practice_export_status(NUMBER).excluded_sessions] == [second]
    assert (out / "pratica-31_v1.xlsx").is_file()


def test_store_problem_offers_unregistered_copy(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    job = harness.client.start_job()
    capture(harness.client, harness.reader, job)
    monkeypatch.setattr(RecoveryStore, "commit", _full_disk)
    with pytest.raises(OSError):
        harness.client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    harness.run()

    [(_, labels)] = harness.dialogs.boxes
    assert "Salva copia non registrata…" in labels and "Esporta parziale…" not in labels


def test_unregistered_copy_is_written_without_a_version(harness: Harness, out: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    job = harness.client.start_job()
    capture(harness.client, harness.reader, job)
    monkeypatch.setattr(RecoveryStore, "commit", _full_disk)
    with pytest.raises(OSError):
        harness.client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
    harness.dialogs.answers = ["Salva copia non registrata"]

    harness.run()

    [written] = list(out.iterdir())
    assert written.name.startswith("pratica-31_non-registrata_") and written.name.endswith("-PARZIALE.xlsx")
    assert harness.dialogs.messages[-1][1] == "Copia non registrata salvata"


# ============================================================
# The partial export from the GUI (final specification, point D)
# ============================================================


def test_partial_export_asks_for_a_reason(harness: Harness) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))
    harness.dialogs.answers = ["Esporta parziale"]

    harness.run()

    assert harness.reasons == [("Esporta parziale", "Perché esporti la pratica 31 incompleta?")]


def test_partial_export_writes_a_partial_version(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))
    harness.dialogs.answers = ["Esporta parziale"]

    harness.run()

    assert harness.dialogs.folders == ["Cartella per pratica-31_v1-PARZIALE.xlsx"]
    assert [(entry.version, entry.kind) for entry in harness.client.practice_history(NUMBER).exports] == [
        (1, "parziale")]


def test_partial_export_writes_its_reason_in_the_workbook(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))
    harness.dialogs.answers = ["Esporta parziale"]

    harness.run()

    book = load_workbook(out / "pratica-31_v1-PARZIALE.xlsx")
    try:
        cells = [str(cell) for row in book["Stato export"].values for cell in row if cell is not None]
    finally:
        book.close()
    assert any("Motivo dell'export parziale: Motivo indicato dal test" in cell for cell in cells)


def test_partial_export_without_a_reason_writes_nothing(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))
    harness.export.reason_prompt = lambda *_args: None
    harness.dialogs.answers = ["Esporta parziale"]

    harness.run()

    assert list(out.iterdir()) == [] and harness.client.practice_history(NUMBER).exports == ()


def test_blank_partial_reason_is_refused_by_the_client(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES,))

    with pytest.raises(ValueError, match="motivo dell'export parziale"):
        harness.client.export_practice(NUMBER, out, partial_reason="   ")


# ============================================================
# The versioned file
# ============================================================


def test_practice_export_never_proposes_a_partial_name(harness: Harness) -> None:
    capture(harness.client, harness.reader, harness.client.start_job())

    harness.run()

    assert harness.dialogs.boxes == []
    assert harness.dialogs.folders == ["Cartella per pratica-31_v1.xlsx"]


def test_practice_export_writes_versioned_file_in_chosen_folder(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job())

    harness.run()

    assert (out / "pratica-31_v1.xlsx").is_file()
    assert harness.dialogs.messages[-1] == (
        "information", "Excel salvato", "Pratica 31 esportata come versione 1: pratica-31_v1.xlsx.")


def test_identical_export_message_mentions_previous_version(harness: Harness, tmp_path: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job())
    harness.client.export_practice(NUMBER, tmp_path)

    harness.run()

    assert "Il contenuto è identico alla versione 1." in harness.dialogs.messages[-1][2]


def test_existing_file_asks_for_another_folder(harness: Harness, out: Path) -> None:
    capture(harness.client, harness.reader, harness.client.start_job())
    (out / "pratica-31_v1.xlsx").write_bytes(b"di un collega")

    harness.run()

    assert harness.dialogs.messages[-1][2] == (
        "Nella cartella esiste già pratica-31_v1.xlsx. Scegli un'altra cartella.")
    assert harness.client.practice_history(NUMBER).exports == ()


def test_practice_summary_shows_last_version(harness: Harness) -> None:
    capture(harness.client, harness.reader, harness.client.start_job())
    harness.run()

    summary = harness.export.practice_summary(NUMBER)

    assert summary.startswith("Pratica 31 · ultima versione v1 (") and summary.endswith("pronta per la v2")


def test_practice_summary_counts_missing_views(harness: Harness) -> None:
    capture(harness.client, harness.reader, harness.client.start_job(), (NOTES, SEARCH, SEARCH_WIDE))

    assert harness.export.practice_summary(NUMBER) == "Pratica 31 · manca 1 vista obbligatoria"


def test_practice_summary_marks_a_change_after_the_export(harness: Harness) -> None:
    job = harness.client.start_job()
    capture(harness.client, harness.reader, job)
    harness.run()
    harness.client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    assert "modificata dopo l'export" in harness.export.practice_summary(NUMBER)
