"""Two capture sessions of numbered practices, read by a synthetic reader (ADR 0056, 0057)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from PIL import Image
from PyQt6.QtCore import QCoreApplication

from local_extraction_client import LocalExtractionClient
from offline_extraction import build_extraction_result
from operator_identity import Operator

SUBJECTS = "Elenco Soggetti"
NOTES = "Note da Richiesta"
OPERATOR = Operator("Mario Rossi", "BANCA\\mrossi")
SECOND_OPERATOR = Operator("Giulia Verdi", "BANCA\\gverdi")


class NoteReader:
    """The practice is the pixel value; the note text is whatever the test sets before a capture."""

    def __init__(self) -> None:
        self.note = "Nota prima sessione"
        self.ndg = "100"

    def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
        practice = str(image.getpixel((0, 0)))
        fields = {"ndg": self.ndg, "denominazione": "Cliente sintetico"}
        if name == SUBJECTS:
            fields.update(ndg_1=self.ndg, denominazione_1="Cliente sintetico", ruolo_1="Intestatario")
        else:
            fields["note_della_richiesta"] = self.note
        return build_extraction_result(name, fields, {}, practice_number=practice, practice_source="dettaglio")


def app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def client(reader: NoteReader, recovery: Path | None = None, operator: Operator | None = OPERATOR,
           **options: Any) -> LocalExtractionClient:
    result = LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=operator, **options)
    if operator is not None:
        result.set_operator(operator)
    return result


def capture(client: LocalExtractionClient, job: str, practice: int, page: str, view: str) -> int:
    order = 4 if page == SUBJECTS else 9
    sequence = client.ingest_frame(job, Image.new("I;16", (16, 16), practice), order, page, practice_view=view)
    deadline = time.monotonic() + 10
    while client.capture_counts(job)[1] <= sequence:
        assert time.monotonic() < deadline, "reading did not complete"
        app().processEvents()
        time.sleep(0.01)
    return sequence


def capture_practice(client: LocalExtractionClient, job: str, practice: int) -> None:
    """Open the practice on Elenco Soggetti, then read its note: two readings of the same practice."""
    capture(client, job, practice, SUBJECTS, "selection")
    capture(client, job, practice, NOTES, "detail")


def unblock(client: LocalExtractionClient, practice: str) -> None:
    """Declare unavailable the mandatory views the synthetic reader cannot show."""
    for view in client.practice_status(practice).missing_views:
        client.declare_view_unavailable(practice, view, "Vista non prevista per la pratica sintetica")
