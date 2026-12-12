"""Verify that the operator can resolve an unattributed PEF capture."""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PIL import Image
from PyQt6.QtWidgets import QApplication
from pytest_bdd import given, scenarios, then, when

from local_extraction_client import LocalExtractionClient, PracticeExportBlocked
from offline_extraction import build_extraction_result, extract_practice_number

scenarios("features/practice_capture_review.feature")

PRACTICE_NUMBER = "10031"
SUBJECTS = "Elenco Soggetti"
CREDIT = "Gestione Fidi e Garanzie"
NOTES = "Note da Richiesta"
SEARCH = "Risultato ricerca"
SEARCH_WIDE = "Risultato ricerca - Colonne estese"
NOTE_FIELD = "note_della_richiesta"
UNVERIFIED_NOTE = "Nota sintetica della pratica 10042"
VERIFIED_NOTE = "Nota verificata della pratica 10031"
EXCLUSION_REASON = "Solo il numero della scheda inattiva era leggibile"


# A list read with the practice in its row (pixel 1); other list frames are browsing.
_LISTED = {
    SEARCH: {"ndg": "100", "denominazione": "Cliente sintetico", "tipo": "BPI Mutui", "stato": "Aperta"},
    SEARCH_WIDE: {"ndg": "100", "creazione": "01/12/2026"},
}


class _ReaderAtOcrBoundary:
    def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
        fields: dict[str, str] = {}
        lines: list[dict[str, str]] = []
        if name in _LISTED and image.getpixel((0, 0)) == 1:
            return build_extraction_result(name, _LISTED[name], {}, practice_number=PRACTICE_NUMBER,
                                           practice_source="elenco")
        if name == CREDIT:
            lines = [{"text": f"N° Pratica: {PRACTICE_NUMBER}"}, {"text": CREDIT}]
            fields = {"ndg": "100", "n_fido": "1", "descrizione": "Mutuo casa", "importo_euro": "100000"}
        elif name == SUBJECTS:
            ndg = "200" if image.getpixel((0, 0)) == 2 else "100"
            lines = [{"text": f"N° Pratica: {PRACTICE_NUMBER}"}, {"text": SUBJECTS}]
            fields = {
                "ndg": ndg, "denominazione": "Cliente sintetico",
                "ndg_1": ndg, "denominazione_1": "Cliente sintetico", "ruolo_1": "Intestatario",
            }
        elif name == NOTES:
            identified = image.getpixel((0, 0)) == 1
            heading = "N° Pratica:" if identified else "PEF 2.0 - Pratica"
            lines = [{"text": f"{heading} {PRACTICE_NUMBER}"}, {"text": "Nota della Richiesta"}]
            fields = {NOTE_FIELD: VERIFIED_NOTE if identified else UNVERIFIED_NOTE}
        number, source = extract_practice_number([], lines)
        return build_extraction_result(name, fields, {}, practice_number=number, practice_source=source)


class _Session:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.client = LocalExtractionClient(pipeline=_ReaderAtOcrBoundary(), recovery_dir=directory)
        self.job = self.client.start_job()

    def wait_for(self, sequence: int) -> None:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if len(self.client.get_results(self.job)) > sequence:
                return
            time.sleep(0.01)
        pytest.fail(f"Capture {sequence} did not publish")

    def reopen(self) -> None:
        self.client.shutdown()
        self.client = LocalExtractionClient(pipeline=_ReaderAtOcrBoundary(), recovery_dir=self.directory)
        assert self.job in self.client.recovered_jobs


@pytest.fixture
def session(qapp: QApplication, tmp_path: Path, isolated_edge_backup: Path) -> Iterator[_Session]:
    opened = _Session(tmp_path / "recovery")
    try:
        yield opened
    finally:
        opened.client.shutdown()


@given("che l'operatore ha acquisito una nota priva di una pratica verificabile", target_fixture="first")
def capture_unverified_note(session: _Session) -> int:
    client, job = session.client, session.job
    screenshot = Image.new("L", (16, 16))
    session.wait_for(client.ingest_frame(job, screenshot, 4, SUBJECTS, practice_view="selection"))
    sequence = client.ingest_frame(job, screenshot, 9, NOTES, practice_view="detail")
    session.wait_for(sequence)
    assert client.export_status(job).unresolved == 1
    return sequence


@given("c'è un'altra nota priva di una pratica verificabile", target_fixture="second")
def capture_second_unverified_note(session: _Session) -> int:
    sequence = session.client.ingest_frame(
        session.job, Image.new("L", (16, 16)), 9, NOTES, practice_view="detail",
    )
    session.wait_for(sequence)
    assert session.client.export_status(session.job).unresolved == 2
    return sequence


@given("ha riacquisito la nota della pratica con la testata leggibile")
def capture_verified_note(session: _Session, tmp_path: Path) -> None:
    client, job = session.client, session.job
    sequence = client.ingest_frame(job, Image.new("L", (16, 16), 1), 9, NOTES, practice_view="detail")
    session.wait_for(sequence)
    practice, = client.get_practices(job)
    assert practice.practice_number == PRACTICE_NUMBER
    assert practice.fields[NOTE_FIELD]["value"] == VERIFIED_NOTE
    assert client.export_status(job).pending == 0
    with pytest.raises(PracticeExportBlocked) as blocked:
        client.export_practice(PRACTICE_NUMBER, tmp_path)
    assert blocked.value.status.unresolved == 1


@given("ha acquisito le altre viste obbligatorie della pratica")
def capture_other_mandatory_views(session: _Session) -> None:
    client, job = session.client, session.job
    for page, view in [(CREDIT, "detail"), (SEARCH, "list"), (SEARCH_WIDE, "list")]:
        session.wait_for(client.ingest_frame(job, Image.new("L", (16, 16), 1), 9, page, practice_view=view))
    assert client.practice_missing_views(PRACTICE_NUMBER) == (NOTES,)


@when("si completano cento altri scatti")
def complete_more_captures(session: _Session) -> None:
    screenshot = Image.new("L", (16, 16))
    for _ in range(100):
        sequence = session.client.ingest_frame(session.job, screenshot, 1, SEARCH, practice_view="list")
    session.wait_for(sequence)


@then("la lettura rimane in Coda tra quelle da verificare")
def check_old_capture_is_visible(session: _Session, first: int) -> None:
    client, job = session.client, session.job
    rows = [row for row in client.queue_snapshot().rows
            if row.session == client.session_label(job) and row.sequence == first]
    assert len(rows) == 1, "The unresolved capture disappeared from Coda"
    assert rows[0].needs_review
    assert client.export_status(job).unresolved == 1


@when("l'operatore esclude la prima lettura indicando un motivo")
def exclude_first_reading(session: _Session, first: int) -> None:
    session.client.exclude_reading(session.job, first, EXCLUSION_REASON)


@then("resta da verificare la seconda lettura")
def check_other_blocker_is_preserved(session: _Session, second: int, tmp_path: Path) -> None:
    client, job = session.client, session.job
    assert {row.sequence for row in client.queue_snapshot().rows if row.job_id == job and row.needs_review} == {
        second,
    }
    assert client.export_status(job).unresolved == 1
    with pytest.raises(PracticeExportBlocked) as blocked:
        client.export_practice(PRACTICE_NUMBER, tmp_path)
    assert blocked.value.status.unresolved == 1


@when("riapre la sessione")
def reopen_session(session: _Session) -> None:
    session.reopen()


@then("la lettura esclusa e il motivo sono recuperabili")
def check_recovered_exclusion(session: _Session, first: int) -> None:
    client, job = session.client, session.job
    row, = [row for row in client.queue_snapshot().rows if row.job_id == job and row.sequence == first]
    assert row.state == "excluded"
    assert row.exclusion_reason == EXCLUSION_REASON
    assert client.get_results(job)[first]["fields"][NOTE_FIELD]["value"] == UNVERIFIED_NOTE


@then("l'Excel della pratica contiene soltanto la nota verificata")
def check_export_after_restart(session: _Session, tmp_path: Path) -> None:
    receipt = session.client.export_practice(PRACTICE_NUMBER, tmp_path)
    assert receipt.path == tmp_path / f"pratica-{PRACTICE_NUMBER}_v1.xlsx"
    workbook = load_workbook(receipt.path, read_only=True)
    try:
        values = {value for row in workbook["Dati Estratti"].values for value in row}
        assert VERIFIED_NOTE in values
        assert UNVERIFIED_NOTE not in values
    finally:
        workbook.close()


def test_verified_capture_cannot_be_excluded(session: _Session) -> None:
    client, job = session.client, session.job
    sequence = client.ingest_frame(job, Image.new("L", (16, 16)), 4, SUBJECTS, practice_view="selection")
    session.wait_for(sequence)

    with pytest.raises(ValueError):
        client.exclude_reading(job, sequence, EXCLUSION_REASON)

    assert [row.practice_number for row in client.get_practices(job)] == [PRACTICE_NUMBER]
    assert client.export_status(job).unresolved == 0


def test_exclusion_preserves_the_ndg_conflict_after_reopening(session: _Session) -> None:
    client, job = session.client, session.job
    session.wait_for(client.ingest_frame(job, Image.new("L", (16, 16)), 4, SUBJECTS, practice_view="selection"))
    conflict = client.ingest_frame(job, Image.new("L", (16, 16), 2), 4, SUBJECTS, practice_view="selection")
    session.wait_for(conflict)
    detail = client.ingest_frame(job, Image.new("L", (16, 16), 1), 9, NOTES, practice_view="detail")
    session.wait_for(detail)
    assert client.export_status(job).unresolved == 2
    client.exclude_reading(job, conflict, "NDG incoerente con la pratica")

    session.reopen()

    practice, = session.client.get_practices(job)
    assert practice.fields[NOTE_FIELD]["value"] is None
    assert session.client.export_status(job).unresolved == 1
