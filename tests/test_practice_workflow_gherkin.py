"""Verify capture coverage, transitions, publication and review with synthetic reads."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from threading import Event
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image
from PyQt6 import QtWidgets
from pytest_bdd import given, scenarios, then, when

import app_paths
from capture_navigation import CaptureNavigation
from local_extraction_client import LocalExtractionClient
from offline_extraction import build_extraction_result
from page_registry import PageRegistry
from ui.process_map import ProcessMap
from workers.capture.bper_capture_worker import BPERCaptureWorker


scenarios("features/practice_workflow.feature")

NUMBER = "10031"
SUBJECTS = "Elenco Soggetti"
FIDI = "Gestione Fidi e Garanzie"
MORTGAGE = "Gestione Fidi e Garanzie - Tooltip IPOTECA"
NOTES = "Note da Richiesta"
LIST = "Risultato ricerca"
HEADER = {"ndg": "100", "denominazione": "Cliente sintetico"}
SUBJECT_ROW = {"ndg_1": "100", "denominazione_1": "Cliente sintetico", "ruolo_1": "Intestatario"}


def _read(name: str, fields: dict[str, str], *, source: str = "dettaglio") -> dict[str, Any]:
    return build_extraction_result(name, fields, {}, practice_number=NUMBER, practice_source=source)


class _Reader:
    def __init__(self) -> None:
        self.answer: Callable[[str], dict[str, Any]] = lambda name: _read(name, {**HEADER, **SUBJECT_ROW})

    def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
        return self.answer(name)


CaptureSession = tuple[LocalExtractionClient, _Reader, str]


@pytest.fixture
def capture_session(qapp: QtWidgets.QApplication, monkeypatch: pytest.MonkeyPatch) -> Iterator[CaptureSession]:
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "2")
    reader = _Reader()
    client = LocalExtractionClient(pipeline=reader)
    try:
        yield client, reader, client.start_job()
    finally:
        client.shutdown()


def _wait_for(check: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.01)
    pytest.fail("The expected capture event was not published within five seconds")


def _submit(session: CaptureSession, page: str, order: int, role: str = "detail",
            *, pixel: int = 0, from_text: bool = False, wait: bool = True) -> int:
    client, _, job = session
    sequence = client.ingest_frame(job, Image.new("L", (16, 16), pixel), order, page,
                                   practice_view=role, view_from_text=from_text)
    if wait:
        _wait_for(lambda: len(client.get_results(job)) > sequence)
    return sequence


def _registry() -> PageRegistry:
    return PageRegistry.load(app_paths.templates_dir() / "prompts.json")


def _timeout(name: str) -> dict[str, Any]:
    raise TimeoutError(f"Synthetic deadline for {name}")


@given("la pratica 10031 è confermata")
def confirm_practice(capture_session: CaptureSession) -> None:
    client, _, job = capture_session
    _submit(capture_session, SUBJECTS, 4, "selection")
    assert [row.practice_number for row in client.get_practices(job)] == [NUMBER]


@given("le Note confermano la pratica 10031")
def confirm_practice_from_notes(capture_session: CaptureSession) -> None:
    client, reader, job = capture_session
    reader.answer = lambda name: _read(name, {**HEADER, "note_della_richiesta": "Nota sintetica"})
    _submit(capture_session, NOTES, 9, "selection")
    assert [row.practice_number for row in client.get_practices(job)] == [NUMBER]


@when("Elenco Soggetti restituisce solo l'anagrafica della testata")
def read_incomplete_subjects(capture_session: CaptureSession) -> None:
    _, reader, _ = capture_session
    reader.answer = lambda name: _read(name, HEADER)
    _submit(capture_session, SUBJECTS, 4)


@then("Elenco Soggetti è da riacquisire e l'export richiede conferma")
def check_subjects_review(capture_session: CaptureSession) -> None:
    client, _, job = capture_session
    navigation = CaptureNavigation(_registry().acquirable("ml"), client.workflow)
    navigation.update(client.get_results(job))
    view = navigation.snapshot(SUBJECTS, "captured", 1)
    assert view["status"] == "review"
    assert SUBJECTS not in view["captured"]
    assert client.export_status(job).unresolved == 1


@given("Gestione Fidi è la vista confermata della pratica 10031", target_fixture="fidi_visit")
def confirm_fidi_visit() -> tuple[CaptureNavigation, PageRegistry]:
    registry = _registry()
    navigation = CaptureNavigation(registry.acquirable("ml"))
    navigation.update([{
        **_read(FIDI, {**HEADER, "n_fido": "42"}),
        "_practice_view": "selection", "_capture_context": 0, "_page_type": FIDI,
    }])
    navigation.observe_screen(registry.resolve(FIDI), paused=False, awaiting_selection=False, confirmed=True)
    return navigation, registry


@when("l'operatore passa direttamente alle Note", target_fixture="transition")
def visit_notes(fidi_visit: tuple[CaptureNavigation, PageRegistry]) -> tuple[str, str, str] | None:
    navigation, registry = fidi_visit
    return navigation.transition_alert(registry.resolve(NOTES), awaiting_selection=False)


@then("i tooltip facoltativi non bloccano la transizione")
def check_optional_transition(transition: tuple[str, str, str] | None) -> None:
    assert transition is None


@when("uno scatto di Gestione Fidi va in timeout")
def time_out_fidi(capture_session: CaptureSession) -> None:
    _, reader, _ = capture_session
    reader.answer = _timeout
    _submit(capture_session, FIDI, 5, from_text=True, pixel=10)


@then("un'altra schermata della famiglia Fidi lascia il timeout aperto")
def check_other_fidi_does_not_replace(capture_session: CaptureSession) -> None:
    client, reader, job = capture_session
    reader.answer = lambda name: {
        **_read(name, {"n_fido": "1", "descrizione": "Mutuo", "importo_euro": "1000"}), "_fidi_view": "screen 5",
    }
    _submit(capture_session, FIDI, 5, from_text=True, pixel=11)
    assert client.export_status(job).unresolved == 1


@then("la rilettura riuscita dello stesso scatto chiude il timeout come tooltip IPOTECA")
def check_exact_fidi_retry(capture_session: CaptureSession) -> None:
    client, reader, job = capture_session
    reader.answer = lambda name: {
        **_read(name, {"tooltip_descrizione_ipoteca": "Ipoteca sintetica"}), "_fidi_view": "screen 8",
    }
    sequence = _submit(capture_session, FIDI, 5, from_text=True, pixel=10)
    rows = {row.sequence: row for row in client.queue_snapshot().rows}
    assert rows[sequence].page == MORTGAGE
    assert rows[1].state == "replaced"
    assert client.export_status(job).unresolved == 0


@given("Mappa mostra Gestione Fidi in coda", target_fixture="process_map")
def map_with_pending_fidi(qapp: QtWidgets.QApplication) -> ProcessMap:
    view = ProcessMap()
    view.set_running(True)
    view.show_progress("session", {"current_page": FIDI, "status": "pending", "visit_id": 1})
    return view


@when("la stessa visita viene identificata come tooltip IPOTECA")
def identify_visit(process_map: ProcessMap) -> None:
    process_map.show_progress("session", {
        "current_page": MORTGAGE, "status": "captured", "visit_id": 1, "screen_practice_number": NUMBER,
    })


@then("la cronologia mostra una sola visita con il nome del tooltip")
def check_one_fidi_visit(process_map: ProcessMap) -> None:
    visits = process_map.findChild(QtWidgets.QTreeWidget, "processVisits")
    assert visits.topLevelItemCount() == 1
    assert visits.topLevelItem(0).text(1) == MORTGAGE


@when("l'elenco di ricerca mostra più pratiche senza identificare una riga")
def browse_list(capture_session: CaptureSession) -> None:
    _, reader, _ = capture_session
    reader.answer = lambda name: build_extraction_result(name, {}, {})
    _submit(capture_session, LIST, 1, "list")


@then("la consultazione compare in Coda e l'export resta disponibile")
def check_list_export(capture_session: CaptureSession) -> None:
    client, _, job = capture_session
    assert client.queue_snapshot().rows[0].state == "browsing"
    assert client.export_status(job).unresolved == 0


@when("una lettura dell'elenco va in timeout")
def time_out_list(capture_session: CaptureSession) -> None:
    _, reader, _ = capture_session
    reader.answer = _timeout
    _submit(capture_session, LIST, 1, "list")


@then("l'export segnala la lettura fallita")
def check_list_timeout(capture_session: CaptureSession) -> None:
    client, _, job = capture_session
    assert client.queue_snapshot().rows[0].state == "timed_out"
    assert client.export_status(job).unresolved == 1


@when("due riletture verificate dell'elenco mostrano a pari confidenza IST e poi PRO")
def change_phase(capture_session: CaptureSession) -> None:
    _, reader, _ = capture_session
    for phase in ("IST", "PRO"):
        reader.answer = lambda name, value=phase: _read(
            name, {**HEADER, "tipo": "Mutuo", "stato": "LAV", "fase": value}, source="elenco",
        )
        _submit(capture_session, LIST, 1, "list")


@then("la fase PEF pubblicata per 10031 è PRO")
def check_current_phase(capture_session: CaptureSession) -> None:
    client, _, job = capture_session
    row, = client.get_practices(job)
    assert row.practice_number == NUMBER
    assert row.fields["fase"]["value"] == "PRO"


@given("il localizzatore rileva una finestra PEF visibile in parte", target_fixture="worker")
def partial_window(capture_session: CaptureSession, monkeypatch: pytest.MonkeyPatch) -> BPERCaptureWorker:
    client, _, job = capture_session
    config = SimpleNamespace(fps=3, router="ml", window_title_contains="")
    worker = BPERCaptureWorker(config, lambda: job, client)
    worker._load_registry()
    worker._router_ready = True

    def grab() -> Image.Image:
        worker._window_partial = True
        return Image.new("RGB", (300, 240), "white")

    monkeypatch.setattr(worker, "_grab_raw", grab)
    return worker


@when("l'operatore richiede uno scatto manuale di Elenco Soggetti", target_fixture="feedback")
def request_manual_capture(worker: BPERCaptureWorker) -> list[str]:
    feedback: list[str] = []
    worker.manual_capture_feedback.connect(feedback.append)
    worker.force_capture(SUBJECTS)
    worker._capture_once()
    return feedback


@then("la Coda resta vuota e la guida chiede di scoprire la finestra")
def check_partial_capture(capture_session: CaptureSession, feedback: list[str]) -> None:
    client, _, _ = capture_session
    assert not client.queue_snapshot().rows
    assert any("Scopri tutta la finestra" in message for message in feedback)


@given("due letture della stessa sessione sono in esecuzione", target_fixture="release_first")
def start_parallel_reads(capture_session: CaptureSession) -> Iterator[Event]:
    _, reader, _ = capture_session
    release = Event()

    def read(name: str) -> dict[str, Any]:
        if name == SUBJECTS and not release.wait(10):
            raise TimeoutError("Synthetic deadline")
        return _read(name, {**HEADER, **SUBJECT_ROW, "note_della_richiesta": "Nota sintetica"})

    reader.answer = read
    try:
        _submit(capture_session, SUBJECTS, 4, "selection", wait=False)
        _submit(capture_session, NOTES, 9, wait=False)
        yield release
    finally:
        release.set()


@when("la seconda è pronta mentre la prima è ancora bloccata")
def await_second_reader(capture_session: CaptureSession) -> None:
    client, _, _ = capture_session
    _wait_for(lambda: any(row.sequence == 1 and row.state == "waiting" for row in client.queue_snapshot().rows))


@then("i risultati entrano in Dati estratti nell'ordine degli scatti")
def check_fifo(capture_session: CaptureSession, release_first: Event) -> None:
    client, _, job = capture_session
    assert client.get_results(job) == []
    release_first.set()
    _wait_for(lambda: len(client.get_results(job)) == 2)
    assert [result["_page_type"] for result in client.get_results(job)] == [SUBJECTS, NOTES]
