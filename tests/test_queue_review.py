"""Operator actions for readings that still block an ordinary Excel export."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image
from PyQt6 import QtWidgets

from local_extraction_client import LocalExtractionClient
from ui.queue_tab import QueueTab


class UnidentifiedNoteReader:
    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict:
        if screen_id == "Nota senza numero":
            return {"fields": {"note_della_richiesta": {"value": "Nota sintetica", "confidence": 1}}, "_status": "OK"}
        return {
            "fields": {"ndg": {"value": "222", "confidence": 1}},
            "_status": "OK",
            "_practice_number": "42",
            "_practice_number_source": "dettaglio",
        }


@pytest.fixture
def review_queue(
    qapp: QtWidgets.QApplication, tmp_path: Path, isolated_edge_backup: Path,
) -> Iterator[tuple[LocalExtractionClient, QueueTab, str]]:
    client = LocalExtractionClient(pipeline=UnidentifiedNoteReader(), recovery_dir=tmp_path / "recovery")
    window = QtWidgets.QWidget()
    queue = QueueTab(client, window)
    QtWidgets.QVBoxLayout(window).addWidget(queue)
    job = client.start_job()
    try:
        image = Image.new("L", (5, 5))
        client.ingest_frame(job, image, page_type="Nota senza numero", practice_view="detail")
        client.ingest_frame(job, image, page_type="Testata", practice_view="selection")
        deadline = time.monotonic() + 8
        while client.capture_counts(job) != (2, 2) and time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.01)
        assert client.capture_counts(job) == (2, 2)
        assert client.export_status(job).unresolved == 1
        window.show()
        yield client, queue, job
    finally:
        window.hide()
        client.shutdown()
        window.deleteLater()


def test_review_filter_shows_only_export_blockers(
    review_queue: tuple[LocalExtractionClient, QueueTab, str],
) -> None:
    _, queue, _ = review_queue
    filter_box = queue.findChild(QtWidgets.QCheckBox)
    assert filter_box is not None
    assert filter_box.text() == "Mostra solo da verificare (1)"
    filter_box.click()

    model = queue.table.model()
    assert model.rowCount() == 1
    assert model.index(0, 2).data() == "Nota senza numero"


def test_exclude_reading_records_the_reason_from_the_confirmation(
    review_queue: tuple[LocalExtractionClient, QueueTab, str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, queue, job = review_queue
    model = queue.table.model()
    note = next(model.index(row, 2) for row in range(model.rowCount())
                if model.index(row, 2).data() == "Nota senza numero")
    queue.table.setCurrentIndex(note)
    button = next((button for button in queue.findChildren(QtWidgets.QPushButton)
                   if button.text() == "Escludi questa lettura"), None)
    assert button is not None and button.isVisible() and button.isEnabled()
    reason = "Numero non verificabile"
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *args: (reason, True)))

    button.click()

    assert client.export_status(job).unresolved == 0
    assert model.index(queue.table.currentIndex().row(), 3).data() == "Esclusa dall’operatore"
    assert reason in queue.next_action.text()
