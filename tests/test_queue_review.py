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


# ============================================================
# A failed reading is excluded, an incomplete one accepted, each with a reason (12/12/2026)
# ============================================================

import local_extraction_client as lec  # noqa: E402
from test_practice_export import OPERATOR, PracticeReader, conflicting_note, failed_reading, incomplete_reading  # noqa: E402


@pytest.fixture
def practice_queue(qapp: QtWidgets.QApplication, tmp_path: Path,
                   isolated_edge_backup: Path) -> Iterator[tuple[lec.LocalExtractionClient, PracticeReader, QueueTab]]:
    reader = PracticeReader()
    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "recovery", operator=OPERATOR)
    window = QtWidgets.QWidget()
    queue = QueueTab(client, window)
    QtWidgets.QVBoxLayout(window).addWidget(queue)
    window.show()
    try:
        yield client, reader, queue
    finally:
        window.hide()
        reader.release.set()
        client.shutdown()
        window.deleteLater()


def _select(queue: QueueTab, job: str, sequence: int) -> None:
    queue._refresh()
    model = queue.table.model()
    [position] = [index for index, row in enumerate(model.rows) if (row.job_id, row.sequence) == (job, sequence)]
    queue.table.setCurrentIndex(model.index(position, 0))


def _buttons(queue: QueueTab) -> list[str]:
    return [button.text() for button in queue.findChildren(QtWidgets.QPushButton) if button.isVisible()]


def _state(queue: QueueTab) -> str:
    return queue.table.model().index(queue.table.currentIndex().row(), 3).data()


def test_failed_reading_offers_only_the_exclusion(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab]) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, failed_reading(client, reader, job))

    assert _buttons(queue) == ["Escludi questa lettura"]


def test_failed_reading_is_excluded_with_the_reason_given(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab],
        monkeypatch: pytest.MonkeyPatch) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, failed_reading(client, reader, job))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *args: ("Schermata illeggibile", True)))

    queue.exclude_button.click()

    assert (_state(queue), client.practice_export_status("31").complete) == ("Esclusa dall’operatore", True)


def test_queue_warns_about_conflicting_digits_without_ordinary_acceptance(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab]) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, conflicting_note(client, reader, job))
    assert "cifre" in _state(queue).lower()
    assert "riacquisisci" in queue.next_action.text().lower()
    assert _buttons(queue) == []


def test_incomplete_reading_offers_only_the_acceptance(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab]) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, incomplete_reading(client, reader, job))

    assert _buttons(queue) == ["Accetta così"]


def test_incomplete_reading_is_accepted_with_the_reason_given(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab],
        monkeypatch: pytest.MonkeyPatch) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, incomplete_reading(client, reader, job))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText",
                        staticmethod(lambda *args: ("Importo vuoto anche in banca", True)))

    queue.accept_button.click()

    assert (_state(queue), "Importo vuoto anche in banca" in queue.next_action.text(),
            client.practice_export_status("31").complete) == ("Accettata incompleta dall’operatore", True, True)


def test_acceptance_without_a_reason_changes_nothing(
        practice_queue: tuple[lec.LocalExtractionClient, PracticeReader, QueueTab],
        monkeypatch: pytest.MonkeyPatch) -> None:
    client, reader, queue = practice_queue
    job = client.start_job()
    _select(queue, job, incomplete_reading(client, reader, job))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *args: ("   ", True)))
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", staticmethod(lambda *args: None))

    queue.accept_button.click()

    assert client.practice_export_status("31").unresolved == 1
