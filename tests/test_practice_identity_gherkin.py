"""Exercise PEF practice ownership from the OCR text to the consolidated row."""

import time
from collections.abc import Iterator
from typing import Any

import pytest
from PIL import Image
from PyQt6.QtWidgets import QApplication
from pytest_bdd import given, scenario, then, when

from local_extraction_client import LocalExtractionClient
from offline_extraction import build_extraction_result, extract_practice_number


VERIFIED_PRACTICE = "10031"
SUBJECTS = "Elenco Soggetti"
NOTES = "Note da Richiesta"
OTHER_PRACTICE_NOTE = "Nota della pratica 10042"


class _ReaderAtOcrBoundary:
    """Supply the recognized text and fields without loading the local models."""

    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
        if screen_id == SUBJECTS:
            lines = [{"text": f"N° Pratica: {VERIFIED_PRACTICE}"}, {"text": SUBJECTS}]
            fields = {"ndg": "100", "denominazione": "Cliente sintetico"}
        else:
            lines = [{"text": f"PEF 2.0 - Pratica {VERIFIED_PRACTICE}"}, {"text": "Nota della Richiesta"}]
            fields = {"note_della_richiesta": OTHER_PRACTICE_NOTE}

        number, source = extract_practice_number([], lines)
        return build_extraction_result(screen_id, fields, {}, practice_number=number, practice_source=source)


@pytest.fixture
def capture_session(qapp: QApplication) -> Iterator[tuple[LocalExtractionClient, str]]:
    client = LocalExtractionClient(pipeline=_ReaderAtOcrBoundary())
    try:
        yield client, client.start_job()
    finally:
        client.shutdown()


def _capture(
    session: tuple[LocalExtractionClient, str], page: str, page_no: int, role: str,
) -> dict[str, Any]:
    client, job = session
    sequence = client.ingest_frame(job, Image.new("RGB", (16, 16)), page_no, page, practice_view=role)
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        results = client.get_results(job)
        if len(results) > sequence:
            return results[sequence]
        time.sleep(0.01)
    pytest.fail(f"The capture of {page} did not complete")


@given("che l'operatore ha acquisito la pratica 10031 con una testata leggibile")
def verify_first_practice(capture_session: tuple[LocalExtractionClient, str]) -> None:
    client, job = capture_session
    _capture(capture_session, SUBJECTS, 4, "selection")
    assert [row.practice_number for row in client.get_practices(job)] == [VERIFIED_PRACTICE]


@when("acquisisce una nota della 10042 con la testata illeggibile e legge solo il numero della scheda inattiva 10031")
def capture_the_other_practices_note(capture_session: tuple[LocalExtractionClient, str]) -> None:
    result = _capture(capture_session, NOTES, 9, "detail")
    assert result["fields"]["note_della_richiesta"]["value"] == OTHER_PRACTICE_NOTE


@when("torna alla testata leggibile di 10031")
def read_the_verified_header_again(capture_session: tuple[LocalExtractionClient, str]) -> None:
    _capture(capture_session, SUBJECTS, 4, "detail")


@then("la nota resta fuori dalla riga della pratica 10031 in Dati estratti")
def check_the_verified_practices_row(capture_session: tuple[LocalExtractionClient, str]) -> None:
    client, job = capture_session
    rows = {record.practice_number: record for record in client.get_practices(job)}
    assert rows[VERIFIED_PRACTICE].fields["note_della_richiesta"]["value"] is None


@scenario("features/practice_identity.feature", "Una scheda inattiva non identifica la pratica della nota")
def test_an_inactive_tab_does_not_claim_a_note() -> None:
    pass
