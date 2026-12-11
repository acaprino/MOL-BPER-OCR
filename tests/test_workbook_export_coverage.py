"""Verify the coverage shown before saving a numbered PEF session."""

import time
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PIL import Image
from PyQt6 import QtCore, QtWidgets
from PyQt6.QtTest import QTest

from local_extraction_client import LocalExtractionClient
from offline_extraction import build_extraction_result
from ui.workbook_export import WorkbookExport


SUBJECTS = "Elenco Soggetti"
NOTES = "Note da Richiesta"


class CoverageReader:
    def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
        practice = str(image.getpixel((0, 0)))
        fields = {"ndg": "100", "denominazione": "Cliente sintetico"}
        if name == SUBJECTS:
            fields.update(ndg_1="100", denominazione_1="Cliente sintetico", ruolo_1="Intestatario")
        else:
            fields["note_della_richiesta"] = "Nota sintetica"
        return build_extraction_result(name, fields, {}, practice_number=practice, practice_source="dettaglio")


def test_export_previews_missing_views_by_practice_with_a_shared_ndg(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = LocalExtractionClient(pipeline=CoverageReader())
    owner = QtWidgets.QWidget()
    export = WorkbookExport(client, owner)
    prompts: list[str] = []
    saved: list[bool] = []
    failures: list[str] = []
    output = tmp_path / "copertura.xlsx"
    original_exec = QtWidgets.QMessageBox.exec

    def inspect_preview(box: QtWidgets.QMessageBox) -> int:
        prompts.append(box.detailedText())
        button = box.defaultButton()
        assert button is not None
        QtCore.QTimer.singleShot(0, button.click)
        return original_exec(box)

    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", inspect_preview)
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *_: None)
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda _, title, body: failures.append(body))
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", lambda _, title, body: failures.append(body))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *_: (str(output), ""))
    export.settled.connect(saved.append)

    try:
        job = client.start_job()
        for practice, page, order, role in (
            (10031, SUBJECTS, 4, "selection"),
            (10042, SUBJECTS, 4, "selection"),
            (10042, NOTES, 9, "detail"),
        ):
            client.ingest_frame(job, Image.new("I", (16, 16), practice), order, page, practice_view=role)
        deadline = time.monotonic() + 5.0
        while client.capture_counts(job)[1] < 3 and time.monotonic() < deadline:
            QTest.qWait(10)
        assert [row.practice_number for row in client.get_practices(job)] == ["10031", "10042"]
        assert not client.export_status(job).incomplete

        export.start(owner, job)
        deadline = time.monotonic() + 5.0
        while not saved and time.monotonic() < deadline:
            QTest.qWait(10)

        assert not failures, failures
        assert len(prompts) == 1
        first, second = prompts[0].split("\n\n")
        assert "Pratica 10031 · 1 di 5 viste obbligatorie acquisite" in first
        assert NOTES in first
        assert "Pratica 10042 · 2 di 5 viste obbligatorie acquisite" in second
        assert "Gestione Fidi e Garanzie" in second
        assert NOTES not in second
        assert saved == [True] and output.is_file()
    finally:
        client.shutdown()


def _export_with_missing_views(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[str], Path]:
    """Export one numbered practice that lacks mandatory views; return the proposed names and the file."""
    client = LocalExtractionClient(pipeline=CoverageReader())
    owner = QtWidgets.QWidget()
    export = WorkbookExport(client, owner)
    proposed: list[str] = []
    saved: list[bool] = []
    output = tmp_path / "scelto.xlsx"
    original_exec = QtWidgets.QMessageBox.exec

    def proceed(box: QtWidgets.QMessageBox) -> int:
        button = box.defaultButton()
        assert button is not None
        QtCore.QTimer.singleShot(0, button.click)
        return original_exec(box)

    def choose(_owner: QtWidgets.QWidget, _title: str, name: str, _filter: str) -> tuple[str, str]:
        proposed.append(name)
        return str(output), ""

    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", proceed)
    monkeypatch.setattr(QtWidgets.QMessageBox, "information", lambda *_: None)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", choose)
    export.settled.connect(saved.append)
    try:
        job = client.start_job()
        client.ingest_frame(job, Image.new("I", (16, 16), 10031), 4, SUBJECTS, practice_view="selection")
        deadline = time.monotonic() + 5.0
        while client.capture_counts(job)[1] < 1 and time.monotonic() < deadline:
            QTest.qWait(10)
        export.start(owner, job)
        deadline = time.monotonic() + 5.0
        while not saved and time.monotonic() < deadline:
            QTest.qWait(10)
        assert saved == [True]
    finally:
        client.shutdown()
    return proposed, output


def test_export_with_missing_views_proposes_a_partial_file_name(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    proposed, _ = _export_with_missing_views(qapp, tmp_path, monkeypatch)

    [name] = proposed
    assert name.startswith("pratiche_") and name.endswith("-PARZIALE.xlsx")


def test_export_with_missing_views_lists_them_inside_the_workbook(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, output = _export_with_missing_views(qapp, tmp_path, monkeypatch)

    status = [[cell for cell in row if cell is not None] for row in load_workbook(output)["Stato export"].values]
    [row] = [row for row in status if row and row[0] == "10031"]
    assert NOTES in row[1] and "Gestione Fidi e Garanzie" in row[1]
