"""One complete, versioned Excel per PEF practice across sessions (ADR 0056, 0057).

A real LocalExtractionClient with a real encrypted recovery store; only the OCR
reader (the extraction boundary), filesystem failures and the store's disk commit
are faked.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import weakref
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest

os.environ.setdefault("LLM_API_KEY", "test-key")

from openpyxl import load_workbook
from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

import app_paths
import excel_export
import local_extraction_client as lec
from excel_export import build_columns
from recovery_store import RecoveryStore
from session_frames import json_bytes

OPERATOR = "Mario Rossi"
NUMBER = "31"
SELECTION = "Elenco Soggetti"
CREDIT = "Gestione Fidi e Garanzie"
NOTES = "Note da Richiesta"
SEARCH = "Risultato ricerca"
SEARCH_WIDE = "Risultato ricerca - Colonne estese"
LEGACY_PAGE = "Scheda storica"
ALL_VIEWS = (SELECTION, CREDIT, NOTES, SEARCH, SEARCH_WIDE)
VIEW_KIND = {SELECTION: "selection", CREDIT: "detail", NOTES: "detail", SEARCH: "list", SEARCH_WIDE: "list"}
# What each view reads by default: the fields the installed workflow requires of it.
DEFAULTS = {
    SELECTION: {"ndg_1": None, "denominazione_1": "Cliente sintetico", "ruolo_1": "Intestatario"},
    CREDIT: {"n_fido": "1", "descrizione": "Mutuo casa", "importo_euro": "100000"},
    NOTES: {"note_della_richiesta": "Nota della richiesta"},
    SEARCH: {"denominazione": "Cliente sintetico", "tipo": "BPI Mutui", "stato": "Aperta"},
    SEARCH_WIDE: {"creazione": "01/12/2026"},
}


# ============================================================
# The OCR boundary and capture helpers
# ============================================================


class PracticeReader:
    """Reads the scripted practice on every view; `held` views wait for `release`."""

    def __init__(self) -> None:
        self.number: str | None = NUMBER
        self.ndg = "123"
        self.values: dict[str, str] = {}
        self.unverified = False
        self.note_conflict = False
        self.failing: set[str] = set()
        self.timing_out: set[str] = set()
        self.held: set[str] = set()
        self.release = threading.Event()

    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
        if screen_id in self.held and not self.release.wait(10):
            raise TimeoutError("lettura trattenuta dal test")
        if screen_id in self.failing:
            raise RuntimeError("lettore non disponibile")
        if screen_id in self.timing_out:
            raise TimeoutError("lettura scaduta")
        if screen_id == LEGACY_PAGE:
            return {"_status": "OK", "fields": {"ndg": {"value": self.ndg, "confidence": 1.0},
                                                "tipo": {"value": "Scheda storica", "confidence": 1.0}}}
        read = {"ndg": self.ndg, **DEFAULTS[screen_id]}
        if screen_id == SELECTION:
            read["ndg_1"] = self.ndg
            read.update({key: value for key, value in self.values.items()
                         if not any(key in fields for fields in DEFAULTS.values())})
        read.update({key: value for key, value in self.values.items() if key in DEFAULTS[screen_id]})
        reply: dict[str, Any] = {"_status": "OK", "fields": {key: {"value": value, "confidence": 1.0}
                                                             for key, value in read.items()}}
        if self.note_conflict and screen_id == NOTES:
            reply["_note_digit_conflict"] = True
            reply["fields"]["note_della_richiesta"]["value"] = None
        if self.unverified:
            reply["_practice_identity_unverified"] = True
        else:
            reply["_practice_number"] = self.number
            reply["_practice_number_source"] = "elenco" if VIEW_KIND[screen_id] == "list" else "dettaglio"
        return reply


_ANNOUNCED: weakref.WeakKeyDictionary[lec.LocalExtractionClient, dict[str, int]] = weakref.WeakKeyDictionary()


def announced(client: lec.LocalExtractionClient) -> dict[str, int]:
    """Results of each session as the client announces its practices (rows, grab numbers) updated."""
    seen = _ANNOUNCED.get(client)
    if seen is None:
        seen = _ANNOUNCED[client] = {}
        owner = weakref.ref(client)

        def record(session: str) -> None:
            current = owner()
            if current is not None:
                seen[session] = len(current.get_results(session))

        client.practices_updated.connect(record, Qt.ConnectionType.DirectConnection)
    return seen


def wait_published(client: lec.LocalExtractionClient, job: str, sequence: int) -> None:
    seen = announced(client)
    deadline = time.monotonic() + 10
    while seen.get(job, 0) <= sequence:
        if time.monotonic() > deadline:
            pytest.fail(f"Capture {sequence} of {job} was not published")
        time.sleep(0.005)


def ingest(client: lec.LocalExtractionClient, job: str, view: str, *, wait: bool = True) -> int:
    announced(client)
    sequence = client.ingest_frame(job, Image.new("L", (4, 4)), page_type=view, practice_view=VIEW_KIND[view])
    if wait:
        wait_published(client, job, sequence)
    return sequence


def capture(client: lec.LocalExtractionClient, reader: PracticeReader, job: str,
            views: Sequence[str] = ALL_VIEWS, *, number: str = NUMBER, ndg: str = "123",
            **values: str) -> list[int]:
    """Open the practice from its subjects page, then read the other views in order."""
    reader.number, reader.ndg, reader.values, reader.unverified = number, ndg, values, False
    return [ingest(client, job, view) for view in (SELECTION, *(view for view in views if view != SELECTION))]


def unverified_note(client: lec.LocalExtractionClient, reader: PracticeReader, job: str,
                    number: str | None = NUMBER) -> int:
    """A note of the practice just opened whose number could not be read: it waits in Coda for review.

    With `number` None the note follows a list view, so no practice is known for it.
    """
    if number is not None:
        reader.number = number
        ingest(client, job, SELECTION)
    reader.unverified = True
    try:
        return ingest(client, job, NOTES)
    finally:
        reader.unverified = False


def data_rows(path: Path) -> list[dict[str, Any]]:
    book = load_workbook(path)
    try:
        keys = [column.schema_key for column in build_columns()]
        return [dict(zip(keys, values)) for values in book["Dati Estratti"].iter_rows(min_row=3, values_only=True)]
    finally:
        book.close()


def write_store(key: str, payload: bytes, directory: Path) -> None:
    """Change the encrypted store as an older build would have left it."""
    store = RecoveryStore(directory, backup_directory=app_paths.backup_dir())
    try:
        store.put(key, payload)
    finally:
        store.close()


@pytest.fixture
def reader() -> PracticeReader:
    held = PracticeReader()
    yield held
    held.release.set()


@pytest.fixture
def recovery(tmp_path: Path, isolated_edge_backup: Path) -> Path:
    return tmp_path / "recovery"


@pytest.fixture
def out(tmp_path: Path) -> Path:
    directory = tmp_path / "consegna"
    directory.mkdir()
    return directory


class Clients:
    """The client of the test, reopened on the same store as after a restart."""

    def __init__(self, reader: PracticeReader, recovery: Path) -> None:
        self.reader, self.recovery = reader, recovery
        self.current = lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR)

    def reopen(self, **options: Any) -> lec.LocalExtractionClient:
        self.current.shutdown()
        if options.get("export_only"):
            self.current = lec.LocalExtractionClient(recovery_dir=self.recovery, operator=OPERATOR, **options)
        else:
            self.current = lec.LocalExtractionClient(pipeline=self.reader, recovery_dir=self.recovery,
                                                     operator=OPERATOR, **options)
        return self.current


@pytest.fixture
def clients(qapp: QApplication, reader: PracticeReader, recovery: Path) -> Iterator[Clients]:
    opened = Clients(reader, recovery)
    yield opened
    opened.current.shutdown()


@pytest.fixture
def client(clients: Clients) -> lec.LocalExtractionClient:
    return clients.current


# ============================================================
# One row per practice across sessions
# ============================================================


def test_practice_read_in_two_sessions_exports_one_row(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                       out: Path) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (CREDIT, NOTES), note_della_richiesta="Nota della prima sessione")
    capture(client, reader, second, (SEARCH, SEARCH_WIDE), tipo="Tipo della seconda sessione")

    receipt = client.export_practice(NUMBER, out)

    assert receipt.path == out / "pratica-31_v1.xlsx"
    assert [(row["note_della_richiesta"], row["tipo"]) for row in data_rows(receipt.path)] == [
        ("Nota della prima sessione", "Tipo della seconda sessione")]


def test_new_credit_keeps_its_own_fields_in_the_workbook_after_recovery(
    clients: Clients, reader: PracticeReader, out: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(DEFAULTS[CREDIT], "rapporto", None)
    client = clients.current
    first = client.start_job()
    capture(client, reader, first, n_fido="F1", importo_euro="100", rapporto="00001")
    assert client.get_practices(first)[0].fields["rapporto"]["value"] == "00001"
    capture(client, reader, client.start_job(), n_fido="F2", importo_euro="200")

    restored = clients.reopen(export_only=True)
    [row] = data_rows(restored.export_practice(NUMBER, out).path)

    assert (row["n_fido"], row["rapporto"], row["importo_euro"]) == ("F2", None, "200")


def test_get_practices_shows_cross_session_row_everywhere(client: lec.LocalExtractionClient,
                                                          reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (CREDIT, NOTES), note_della_richiesta="Nota della prima sessione")
    capture(client, reader, second, (SEARCH, SEARCH_WIDE), tipo="Tipo della seconda sessione")

    rows = [record for job in (first, second) for record in client.get_practices(job)]

    assert [(row.fields["note_della_richiesta"]["value"], row.fields["tipo"]["value"]) for row in rows] == [
        ("Nota della prima sessione", "Tipo della seconda sessione")] * 2


def test_practice_numbers_list_practices_in_numeric_order(client: lec.LocalExtractionClient,
                                                          reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,), number="100")
    capture(client, reader, job, (NOTES,), number="31")

    assert client.practice_numbers() == ("31", "100")


def test_session_label_shows_the_date(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))

    assert re.fullmatch(r"Sessione 1 · \d\d/\d\d/\d{4} \d\d:\d\d", client.session_label(job))


def test_practice_sessions_list_every_session_that_read_the_practice(client: lec.LocalExtractionClient,
                                                                     reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, second, (NOTES,))

    assert [(item.ref.ordinal, item.readings, item.ndg) for item in client.practice_sessions(NUMBER)] == [
        (1, 2, "123"), (2, 2, "123")]


# ============================================================
# Versions
# ============================================================


def test_second_export_is_version_two(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    capture(client, reader, client.start_job())

    names = [client.export_practice(NUMBER, out).path.name for _ in range(2)]

    assert names == ["pratica-31_v1.xlsx", "pratica-31_v2.xlsx"]


def test_identical_export_is_marked(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    capture(client, reader, client.start_job())
    client.export_practice(NUMBER, out)

    client.export_practice(NUMBER, out)

    assert [entry.identical_to for entry in client.practice_history(NUMBER).exports] == [None, 1]


def test_changed_field_is_listed_in_next_version(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                 out: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.export_practice(NUMBER, out)
    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    client.export_practice(NUMBER, out)

    assert client.practice_history(NUMBER).exports[1].changes == (("tipo", "BPI Mutui", "Mutuo corretto"),)


def test_workbook_carries_its_version(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    capture(client, reader, client.start_job())

    path = client.export_practice(NUMBER, out).path

    book = load_workbook(path)
    try:
        assert (book.sheetnames, book.properties.identifier) == (["Dati Estratti", "Versioni"], "pef:31:v1")
    finally:
        book.close()


def test_versions_survive_restart(clients: Clients, reader: PracticeReader, out: Path) -> None:
    capture(clients.current, reader, clients.current.start_job())
    clients.current.export_practice(NUMBER, out)

    reopened = clients.reopen()

    assert reopened.practice_export_status(NUMBER).next_version == 2


def test_unexported_practices_after_correction(client: lec.LocalExtractionClient, reader: PracticeReader,
                                               out: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.export_practice(NUMBER, out)
    assert client.unexported_practices() == ()

    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    assert client.unexported_practices() == ("31",)


def test_failed_write_records_non_riuscita_and_burns_the_number(client: lec.LocalExtractionClient,
                                                                reader: PracticeReader, out: Path,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    capture(client, reader, client.start_job())

    def locked_folder(temporary: Path, destination: Path) -> None:
        raise PermissionError("cartella di sola lettura")

    with monkeypatch.context() as patch:
        patch.setattr(excel_export, "publish_new_file", locked_folder)
        with pytest.raises(PermissionError):
            client.export_practice(NUMBER, out)

    assert [(entry.outcome, entry.error) for entry in client.practice_history(NUMBER).exports] == [
        ("non riuscita", "PermissionError")]
    assert client.export_practice(NUMBER, out).path.name == "pratica-31_v2.xlsx"


def test_reservation_failure_writes_no_file(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    capture(client, reader, client.start_job())

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.export_practice(NUMBER, out)

    assert list(out.iterdir()) == []


def test_existing_file_is_refused_before_reserving(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                   out: Path) -> None:
    capture(client, reader, client.start_job())
    (out / "pratica-31_v1.xlsx").write_bytes(b"consegnato a mano")

    with pytest.raises(FileExistsError):
        client.export_practice(NUMBER, out)

    assert client.practice_export_status(NUMBER).next_version == 1


class _Crash(BaseException):
    """The process dies between the reservation and the outcome."""


def test_crash_after_reservation_reads_esito_non_registrato(clients: Clients, reader: PracticeReader, out: Path,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    capture(clients.current, reader, clients.current.start_job())

    def power_cut(temporary: Path, destination: Path) -> None:
        raise _Crash()

    with monkeypatch.context() as patch:
        patch.setattr(excel_export, "publish_new_file", power_cut)
        with pytest.raises(_Crash):
            clients.current.export_practice(NUMBER, out)

    reopened = clients.reopen()

    assert [entry.outcome for entry in reopened.practice_history(NUMBER).exports] == ["esito non registrato"]
    assert reopened.practice_export_status(NUMBER).next_version == 2


# ============================================================
# Completeness
# ============================================================


def test_pending_reading_blocks_complete_export(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                out: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    reader.held = {NOTES}
    ingest(client, job, NOTES, wait=False)

    with pytest.raises(lec.PracticeExportBlocked) as blocked:
        client.export_practice(NUMBER, out)

    assert (blocked.value.status.pending, list(out.iterdir())) == (1, [])
    assert client.practice_export_status(NUMBER).next_version == 1


def test_unresolved_reading_in_another_session_blocks(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                      out: Path) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first)
    unverified_note(client, reader, first)
    capture(client, reader, second)

    with pytest.raises(lec.PracticeExportBlocked) as blocked:
        client.export_practice(NUMBER, out)

    assert blocked.value.status.unresolved == 1


def test_reading_of_another_practice_does_not_block(client: lec.LocalExtractionClient,
                                                    reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    unverified_note(client, reader, job, "42")

    assert client.practice_export_status(NUMBER).complete


def test_reading_without_a_known_practice_blocks_every_practice_of_its_session(
        client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    unverified_note(client, reader, job, None)

    assert client.practice_export_status(NUMBER).unresolved == 1


def test_missing_mandatory_view_blocks_complete_export(client: lec.LocalExtractionClient,
                                                       reader: PracticeReader) -> None:
    capture(client, reader, client.start_job(), (NOTES, SEARCH, SEARCH_WIDE))

    assert client.practice_export_status(NUMBER).missing_views == (CREDIT,)


def test_view_captured_in_another_session_completes_the_practice(client: lec.LocalExtractionClient,
                                                                 reader: PracticeReader) -> None:
    capture(client, reader, client.start_job(), (NOTES, SEARCH, SEARCH_WIDE))
    capture(client, reader, client.start_job(), (CREDIT,))

    assert client.practice_missing_views(NUMBER) == ()


def test_unconfirmed_draft_blocks_complete_export(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)

    client.set_cell_draft(job, "pef:31", "tipo", "Mutuo in corso di battitura")

    assert [ref.ordinal for ref in client.practice_export_status(NUMBER).draft_sessions] == [1]


def test_identity_conflict_blocks_export(client: lec.LocalExtractionClient, reader: PracticeReader,
                                         out: Path) -> None:
    capture(client, reader, client.start_job(), ndg="123")
    capture(client, reader, client.start_job(), ndg="456")

    with pytest.raises(lec.PracticeExportBlocked) as blocked:
        client.export_practice(NUMBER, out)

    assert [(ndg, [ref.ordinal for ref in refs]) for ndg, refs in blocked.value.status.identity_conflict] == [
        ("123", [1]), ("456", [2])]


def test_excluding_a_session_resolves_the_conflict(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                   out: Path) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ndg="123")
    capture(client, reader, second, (), ndg="456", professione_principale="Professione di un altro cliente")

    remaining = client.exclude_practice_session(NUMBER, second, "Pratica letta sul cliente sbagliato")
    row, = data_rows(client.export_practice(NUMBER, out).path)

    assert (remaining, row["ndg"], row["professione_principale"]) == (1, "123", None)


def test_excluded_session_rows_are_not_correctable(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ndg="123")
    capture(client, reader, second, (), ndg="456")
    client.exclude_practice_session(NUMBER, second, "Pratica letta sul cliente sbagliato")

    with pytest.raises(ValueError, match="esclusa dalla pratica 31"):
        client.set_correction(second, "pef:31", "tipo", "Mutuo")


def test_excluded_session_shows_its_own_row_with_the_reason(client: lec.LocalExtractionClient,
                                                            reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ndg="123")
    capture(client, reader, second, (), ndg="456")

    client.exclude_practice_session(NUMBER, second, "Pratica letta sul cliente sbagliato")

    row, = client.get_practices(second)
    assert (row.ndg, row.excluded_reason) == ("456", "Pratica letta sul cliente sbagliato")


def test_readmitted_session_contributes_again(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first)
    capture(client, reader, second, (), professione_principale="Impiegato")
    client.exclude_practice_session(NUMBER, second, "Sessione da verificare")

    contributing = client.readmit_practice_session(NUMBER, second, "Verificata sulla testata")

    assert (contributing, client.practice_record(NUMBER).fields["professione_principale"]["value"]) == (
        2, "Impiegato")


def test_readmission_is_logged_without_its_reason(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                  capsys: pytest.CaptureFixture[str]) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first)
    capture(client, reader, second, ())
    client.exclude_practice_session(NUMBER, second, "Sessione da verificare")

    client.readmit_practice_session(NUMBER, second, "Verificata sulla testata")

    out = capsys.readouterr().out
    assert "[RIAMMISSIONE] pratica 31 · Sessione 2 riammessa · operatore Mario Rossi" in out
    assert "Verificata sulla testata" not in out


def test_readmission_survives_restart(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first)
    capture(client, reader, second, (), professione_principale="Impiegato")
    client.exclude_practice_session(NUMBER, second, "Sessione da verificare")
    client.readmit_practice_session(NUMBER, second, "Verificata sulla testata")

    reopened = clients.reopen()

    assert reopened.practice_record(NUMBER).fields["professione_principale"]["value"] == "Impiegato"


def test_readmitting_a_session_that_is_not_excluded_is_refused(client: lec.LocalExtractionClient,
                                                               reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)

    with pytest.raises(ValueError):
        client.readmit_practice_session(NUMBER, job, "Nessun motivo")


def test_excluded_session_is_offered_for_readmission(client: lec.LocalExtractionClient,
                                                     reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first)
    capture(client, reader, second, ())

    client.exclude_practice_session(NUMBER, second, "Sessione da verificare")

    assert [(ref.ordinal, reason) for ref, reason in client.practice_export_status(NUMBER).excluded_sessions] == [
        (2, "Sessione da verificare")]


# ============================================================
# Views declared unavailable (lead decision 1)
# ============================================================


def test_mandatory_view_skip_needs_a_reason(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))

    with pytest.raises(ValueError):
        client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1], reason="  ")


def test_declared_unavailable_mandatory_view_completes_the_practice(client: lec.LocalExtractionClient,
                                                                    reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))

    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1],
                                      reason="Fido non ancora istruito")

    assert client.practice_export_status(NUMBER).complete


def test_declared_view_is_an_info_line_of_the_export_status(client: lec.LocalExtractionClient,
                                                            reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))

    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1],
                                      reason="Fido non ancora istruito")

    assert client.practice_export_status(NUMBER).info_lines() == (
        "Viste dichiarate non disponibili: Gestione Fidi e Garanzie (motivo registrato)",)


def test_restored_view_is_required_again(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1],
                                      reason="Fido non ancora istruito")

    client.record_navigation_decision(job, "pef:31", CREDIT, "restore", sequences[-1])

    assert client.practice_missing_views(NUMBER) == (CREDIT,)


def test_view_decision_records_reason_time_and_operator(client: lec.LocalExtractionClient,
                                                        reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES,))

    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1],
                                      reason="  Fido   non ancora istruito ")

    decision, = client.navigation_decisions(job)
    assert (decision["reason"], decision["operator"], decision["at"].endswith("+00:00")) == (
        "Fido non ancora istruito", OPERATOR, True)


def test_declared_view_survives_restart(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1],
                                      reason="Fido non ancora istruito")

    reopened = clients.reopen()

    assert reopened.practice_export_status(NUMBER).complete


# ============================================================
# Corrections across sessions
# ============================================================


def test_correction_latest_wins_across_sessions(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, second, (NOTES,))

    client.set_correction(first, "pef:31", "tipo", "Correzione della prima sessione")
    client.set_correction(second, "pef:31", "tipo", "Correzione della seconda sessione")

    assert [record.fields["tipo"]["value"] for job in (first, second) for record in client.get_practices(job)] == [
        "Correzione della seconda sessione"] * 2


def test_restore_shows_the_extracted_value(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    client.clear_correction(job, "pef:31", "tipo")

    assert client.practice_record(NUMBER).fields["tipo"]["value"] == "BPI Mutui"


def test_corrections_survive_restart(clients: Clients, reader: PracticeReader) -> None:
    job = clients.current.start_job()
    capture(clients.current, reader, job)
    clients.current.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    reopened = clients.reopen()

    assert reopened.practice_record(NUMBER).fields["tipo"]["value"] == "Mutuo corretto"


def _legacy_correction(clients: Clients, reader: PracticeReader) -> str:
    """A practice corrected by a build that kept pef: corrections in the session's edits."""
    job = clients.current.start_job()
    capture(clients.current, reader, job)
    clients.current.shutdown()
    write_store(f"edits/{job}", json_bytes({"corrections": {"pef:31": {"tipo": "Correzione storica"}},
                                            "draft": None}), clients.recovery)
    clients.reopen()
    return job


def test_legacy_pef_correction_still_applies(clients: Clients, reader: PracticeReader) -> None:
    _legacy_correction(clients, reader)

    assert clients.current.practice_record(NUMBER).fields["tipo"]["value"] == "Correzione storica"


def test_legacy_pef_correction_is_overridden(clients: Clients, reader: PracticeReader) -> None:
    job = _legacy_correction(clients, reader)

    clients.current.set_correction(job, "pef:31", "tipo", "Correzione nuova")

    assert clients.current.practice_record(NUMBER).fields["tipo"]["value"] == "Correzione nuova"


def test_restore_after_a_legacy_correction_shows_the_extracted_value(clients: Clients,
                                                                     reader: PracticeReader) -> None:
    job = _legacy_correction(clients, reader)

    clients.current.clear_correction(job, "pef:31", "tipo")

    assert clients.current.practice_record(NUMBER).fields["tipo"]["value"] == "BPI Mutui"


def test_correction_and_draft_clear_are_one_commit(clients: Clients, reader: PracticeReader,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    job = clients.current.start_job()
    capture(clients.current, reader, job)
    clients.current.set_cell_draft(job, "pef:31", "tipo", "Mutuo corr")

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    with monkeypatch.context() as patch:
        patch.setattr(RecoveryStore, "commit", full_disk)
        with pytest.raises(OSError):
            clients.current.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
    reopened = clients.reopen()

    assert (reopened.practice_record(NUMBER).fields["tipo"]["value"], reopened.get_cell_draft(job)["text"]) == (
        "BPI Mutui", "Mutuo corr")


def test_failed_correction_leaves_the_row_unchanged(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job)

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    assert client.practice_record(NUMBER).fields["tipo"]["value"] == "BPI Mutui"


# ============================================================
# Legacy NDG sessions and the session workbook
# ============================================================


def test_legacy_ndg_session_stays_on_session_export(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                    tmp_path: Path) -> None:
    capture(client, reader, client.start_job())
    legacy = client.start_job()
    reader.ndg = "555"
    sequence = client.ingest_frame(legacy, Image.new("L", (4, 4)), page_type=LEGACY_PAGE)
    wait_published(client, legacy, sequence)

    written = client.export_workbook(legacy, str(tmp_path / "sessione.xlsx"))

    assert (client.practice_numbers(), written) == (("31",), 1)


def test_session_export_of_pef_only_session_is_refused(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                       tmp_path: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)

    with pytest.raises(ValueError, match="Esporta pratica"):
        client.export_workbook(job, str(tmp_path / "sessione.xlsx"))


# ============================================================
# Operator, log and emergency export
# ============================================================


def test_operator_recorded_everywhere(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1], reason="Fido non istruito")
    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
    client.export_practice(NUMBER, out)

    history = client.practice_history(NUMBER)

    assert {entry.operator for group in (history.grabs, history.corrections, history.exports, history.decisions,
                                         history.sessions) for entry in group} == {OPERATOR}


def test_operator_is_logged_at_start(qapp: QApplication, reader: PracticeReader,
                                     capsys: pytest.CaptureFixture[str]) -> None:
    opened = lec.LocalExtractionClient(pipeline=reader, operator="  Mario   Rossi ")
    opened.shutdown()

    assert "[OPERATORE] Mario Rossi" in capsys.readouterr().out


def test_blank_operator_is_refused(qapp: QApplication, reader: PracticeReader) -> None:
    with pytest.raises(ValueError):
        lec.LocalExtractionClient(pipeline=reader, operator="   ")


def test_logs_carry_no_field_values(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path,
                                    capsys: pytest.CaptureFixture[str]) -> None:
    job = client.start_job()
    capture(client, reader, job, ndg="98765432", tipo="Valore riservato del tipo")
    client.set_correction(job, "pef:31", "note_della_richiesta", "Correzione riservata")
    client.export_practice(NUMBER, out)

    log = capsys.readouterr().out

    assert "[VERSIONE] pratica 31 v1" in log
    assert not [secret for secret in ("98765432", "Valore riservato", "Correzione riservata", "Cliente sintetico")
                if secret in log]


def test_emergency_export_refuses_an_incomplete_practice(clients: Clients, reader: PracticeReader,
                                                        out: Path) -> None:
    capture(clients.current, reader, clients.current.start_job(), (NOTES,))
    offline = clients.reopen(export_only=True)

    with pytest.raises(lec.PracticeExportBlocked):
        offline.export_practice(NUMBER, out, emergency=True)
    assert list(out.iterdir()) == []


def test_note_preview_blocks_export_across_restart_until_a_complete_recapture(
    clients: Clients, reader: PracticeReader, out: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_offline_extraction import read_request_note

    client = clients.current
    job = client.start_job()
    capture(client, reader, job, (CREDIT, SEARCH, SEARCH_WIDE))
    key = "note_della_richiesta"
    preview = read_request_note(monkeypatch, expanded=False)
    reader.values = {key: preview["fields"][key]["value"] or ""}
    sequence = ingest(client, job, NOTES)

    assert queue_state(client, job, sequence) == "incomplete"
    with pytest.raises(lec.PracticeExportBlocked):
        client.export_practice(NUMBER, out)
    offline = clients.reopen(export_only=True)
    with pytest.raises(lec.PracticeExportBlocked):
        offline.export_practice(NUMBER, out, emergency=True)
    assert list(out.iterdir()) == []

    restored = clients.reopen()
    expanded = read_request_note(monkeypatch, expanded=True, rows=3, labeled=False)
    reader.values = {key: expanded["fields"][key]["value"]}
    ingest(restored, job, NOTES)
    assert queue_state(restored, job, sequence) == "replaced"
    [row] = data_rows(restored.export_practice(NUMBER, out).path)
    assert row[key] == "Riga0\nRiga1\nRiga2"


def test_emergency_export_of_a_complete_practice_is_a_complete_version(clients: Clients, reader: PracticeReader,
                                                                       out: Path) -> None:
    capture(clients.current, reader, clients.current.start_job())
    offline = clients.reopen(export_only=True)

    receipt = offline.export_practice(NUMBER, out, emergency=True)

    book = load_workbook(receipt.path)
    try:
        assert (receipt.path.name, book.sheetnames, offline.practice_history(NUMBER).exports[0].kind) == (
            "pratica-31_v1.xlsx", ["Dati Estratti", "Versioni"], "completo")
    finally:
        book.close()


def _read_only_medium(self: RecoveryStore, changes: Any) -> None:
    raise OSError("supporto di sola lettura")


def test_emergency_export_with_unwritable_store_writes_unregistered_copy(clients: Clients, reader: PracticeReader,
                                                                         out: Path,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    capture(clients.current, reader, clients.current.start_job())
    offline = clients.reopen(export_only=True)

    monkeypatch.setattr(RecoveryStore, "commit", _read_only_medium)
    receipt = offline.export_practice(NUMBER, out, emergency=True)

    assert receipt.version is None
    assert re.fullmatch(r"pratica-31_non-registrata_\d{8}-\d{6}\.xlsx", receipt.path.name)


def test_emergency_export_with_unwritable_store_refuses_an_incomplete_practice(
        clients: Clients, reader: PracticeReader, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    capture(clients.current, reader, clients.current.start_job(), (NOTES,))
    offline = clients.reopen(export_only=True)

    monkeypatch.setattr(RecoveryStore, "commit", _read_only_medium)
    with pytest.raises(lec.PracticeExportBlocked):
        offline.export_practice(NUMBER, out, emergency=True)
    assert list(out.iterdir()) == []


def test_unregistered_copy_needs_a_broken_store(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                out: Path) -> None:
    capture(client, reader, client.start_job())

    with pytest.raises(ValueError):
        client.export_unregistered_copy(NUMBER, out)


def test_unregistered_copy_is_offered_when_the_store_breaks(client: lec.LocalExtractionClient,
                                                            reader: PracticeReader, out: Path,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job)

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    path = client.export_unregistered_copy(NUMBER, out)
    book = load_workbook(path)
    try:
        assert "NON REGISTRATA" in book["Stato export"].cell(1, 1).value
    finally:
        book.close()


def test_unregistered_copy_of_a_complete_practice_is_not_marked_partial(
        client: lec.LocalExtractionClient, reader: PracticeReader, out: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job)

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    path = client.export_unregistered_copy(NUMBER, out)
    book = load_workbook(path)
    try:
        cells = [str(cell) for row in book["Stato export"].values for cell in row if cell is not None]
        assert ("PARZIALE" not in path.name, "PARZIALE" in (book.properties.keywords or "")) == (True, False)
        assert not [cell for cell in cells if "PARZIALE" in cell or "non essere complete" in cell]
    finally:
        book.close()


def test_unregistered_copy_refuses_an_incomplete_practice(client: lec.LocalExtractionClient,
                                                          reader: PracticeReader, out: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job, (NOTES,))

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    with pytest.raises(lec.PracticeExportBlocked):
        client.export_unregistered_copy(NUMBER, out)
    assert list(out.iterdir()) == []


def test_store_problem_blocks_the_complete_export(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    job = client.start_job()
    capture(client, reader, job)

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)
    with pytest.raises(OSError):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    assert client.practice_export_status(NUMBER).store_problem


def test_status_names_the_next_file(client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    capture(client, reader, client.start_job())
    client.export_practice(NUMBER, out)

    status = client.practice_export_status(NUMBER)

    assert (status.next_version, status.file_name, status.identical_to, status.exported) == (
        2, "pratica-31_v2.xlsx", 1, True)


def test_exclusion_of_a_reading_is_listed_in_the_practice_history(client: lec.LocalExtractionClient,
                                                                  reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    sequence = unverified_note(client, reader, job)

    client.exclude_reading(job, sequence, "Nota di un'altra scheda")

    assert [(entry.scope, entry.reason, entry.operator) for entry in client.practice_history(NUMBER).decisions] == [
        ("lettura", "Nota di un'altra scheda", OPERATOR)]


def test_session_store_record_keeps_the_operator(clients: Clients, reader: PracticeReader) -> None:
    job = clients.current.start_job()
    capture(clients.current, reader, job, (NOTES,))
    clients.current.shutdown()

    store = RecoveryStore(clients.recovery, backup_directory=app_paths.backup_dir())
    try:
        record = json.loads(store.read(f"session/{job}"))
    finally:
        store.close()

    assert (record["v"], record["ordinal"], record["operator"]) == (2, 1, OPERATOR)


# ============================================================
# Across sessions the most recent reading wins (final specification, point 4)
# ============================================================


def test_later_session_value_wins_over_an_equally_confident_older_one(client: lec.LocalExtractionClient,
                                                                       reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto nella prima sessione")
    capture(client, reader, second, (SEARCH,), tipo="Tipo letto nella seconda sessione")

    assert client.practice_record(NUMBER).fields["tipo"]["value"] == "Tipo letto nella seconda sessione"


def test_older_session_value_stays_when_the_later_one_does_not_read_the_field(
        client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,), note_della_richiesta="Nota della prima sessione")
    capture(client, reader, second, (SEARCH,))

    assert client.practice_record(NUMBER).fields["note_della_richiesta"]["value"] == "Nota della prima sessione"


def test_reading_in_a_resumed_older_session_wins_when_it_is_the_most_recent(
        client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, second, (SEARCH,), tipo="Tipo letto prima")
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto dopo, nella sessione ripresa")

    assert client.practice_record(NUMBER).fields["tipo"]["value"] == "Tipo letto dopo, nella sessione ripresa"


def test_later_reading_that_contradicts_a_correction_is_flagged(client: lec.LocalExtractionClient,
                                                                 reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto")
    client.set_correction(first, "pef:31", "tipo", "Tipo corretto")

    capture(client, reader, second, (SEARCH,), tipo="Tipo letto di nuovo")

    assert client.practice_export_status(NUMBER).contradicted == ("Tipo",)


def test_correction_still_wins_over_a_contradicting_later_reading(client: lec.LocalExtractionClient,
                                                                   reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto")
    client.set_correction(first, "pef:31", "tipo", "Tipo corretto")

    capture(client, reader, second, (SEARCH,), tipo="Tipo letto di nuovo")

    assert client.practice_record(NUMBER).fields["tipo"]["value"] == "Tipo corretto"


def test_later_reading_that_confirms_a_correction_is_not_flagged(client: lec.LocalExtractionClient,
                                                                  reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto")
    client.set_correction(first, "pef:31", "tipo", "Tipo corretto")

    capture(client, reader, second, (SEARCH,), tipo="Tipo  corretto")

    assert client.practice_export_status(NUMBER).contradicted == ()


def test_reading_before_the_correction_is_not_a_contradiction(client: lec.LocalExtractionClient,
                                                              reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job, (SEARCH,), tipo="Tipo letto")

    client.set_correction(job, "pef:31", "tipo", "Tipo corretto")

    assert client.practice_export_status(NUMBER).contradicted == ()


def test_contradiction_is_an_info_line_of_the_export_status(client: lec.LocalExtractionClient,
                                                            reader: PracticeReader) -> None:
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (SEARCH,), tipo="Tipo letto")
    client.set_correction(first, "pef:31", "tipo", "Tipo corretto")
    capture(client, reader, second, (SEARCH,), tipo="Tipo letto di nuovo")

    assert client.practice_export_status(NUMBER).info_lines() == (
        "Letture successive diverse dalla correzione dell'operatore: Tipo. Verifica i valori.",)


# ============================================================
# Each version records its export id, its archive and the SHA-256 of its file (ADR 0057)
# ============================================================


def test_written_version_records_the_sha256_of_its_file(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                        out: Path) -> None:
    import hashlib

    capture(client, reader, client.start_job())
    path = client.export_practice(NUMBER, out).path

    [entry] = client.practice_history(NUMBER).exports

    assert entry.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_each_version_has_its_own_export_id(client: lec.LocalExtractionClient, reader: PracticeReader,
                                            out: Path) -> None:
    capture(client, reader, client.start_job())
    client.export_practice(NUMBER, out)
    client.export_practice(NUMBER, out)

    first, second = client.practice_history(NUMBER).exports

    assert first.export_id and second.export_id and first.export_id != second.export_id


def test_workbook_names_its_export_and_archive(client: lec.LocalExtractionClient, reader: PracticeReader,
                                               out: Path) -> None:
    capture(client, reader, client.start_job())
    path = client.export_practice(NUMBER, out).path
    [entry] = client.practice_history(NUMBER).exports

    book = load_workbook(path)
    try:
        category = book.properties.category
    finally:
        book.close()

    assert category == f"export {entry.export_id} · archivio {client._store.identity}"


def test_versioni_sheet_lists_no_intermediate_correction(client: lec.LocalExtractionClient,
                                                         reader: PracticeReader, out: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_correction(job, "pef:31", "tipo", "Valore intermedio")
    client.set_correction(job, "pef:31", "tipo", "Valore finale")

    path = client.export_practice(NUMBER, out).path

    book = load_workbook(path)
    try:
        cells = {str(cell) for row in book["Versioni"].values for cell in row if cell is not None}
    finally:
        book.close()
    assert "Valore intermedio" not in cells


# ============================================================
# A copy written while the store failed is recorded at the next start (ADR 0057)
# ============================================================


def _unregistered_copy(clients: Clients, reader: PracticeReader, out: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    job = clients.current.start_job()
    capture(clients.current, reader, job)

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    with monkeypatch.context() as patch:
        patch.setattr(RecoveryStore, "commit", full_disk)
        with pytest.raises(OSError):
            clients.current.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
        return clients.current.export_unregistered_copy(NUMBER, out)


def test_unregistered_copy_is_recorded_at_the_next_start(clients: Clients, reader: PracticeReader, out: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    path = _unregistered_copy(clients, reader, out, monkeypatch)

    reopened = clients.reopen()

    [entry] = [item for item in reopened.practice_history(NUMBER).decisions if item.subject == path.name]
    assert (entry.decision, entry.operator) == ("Copia scritta senza versione, registrata al riavvio", OPERATOR)
    event = next(event for event in reopened._ledgers[NUMBER].events if getattr(event, "file", None) == path.name)
    assert event.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()


def test_unregistered_copy_memo_has_no_field_values(clients: Clients, reader: PracticeReader, out: Path,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    _unregistered_copy(clients, reader, out, monkeypatch)

    [memo] = (clients.recovery / lec.UNREGISTERED_MEMOS).glob("*.json")

    assert set(json.loads(memo.read_text(encoding="utf-8"))) == {"number", "file", "written_at", "sha256", "operator"}


def test_unregistered_copy_is_recorded_once(clients: Clients, reader: PracticeReader, out: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    path = _unregistered_copy(clients, reader, out, monkeypatch)
    clients.reopen()

    reopened = clients.reopen()

    assert len([item for item in reopened.practice_history(NUMBER).decisions if item.subject == path.name]) == 1


# ============================================================
# A reading that stays to review is closed in Coda with a reason (decision of 12/12/2026)
# ============================================================


def queue_state(client: lec.LocalExtractionClient, job: str, sequence: int) -> str:
    [row] = [row for row in client.queue_snapshot().rows if (row.job_id, row.sequence) == (job, sequence)]
    return row.state


def failed_reading(client: lec.LocalExtractionClient, reader: PracticeReader, job: str, *,
                   timed_out: bool = False) -> int:
    """A complete practice, then one more reading of its notes that the reader cannot read."""
    capture(client, reader, job)
    (reader.timing_out if timed_out else reader.failing).add(NOTES)
    try:
        return ingest(client, job, NOTES)
    finally:
        reader.timing_out.clear()
        reader.failing.clear()


def incomplete_reading(client: lec.LocalExtractionClient, reader: PracticeReader, job: str) -> int:
    """A practice whose credit view lacks a required field: that reading is incomplete."""
    capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    reader.values = {"importo_euro": None}
    return ingest(client, job, CREDIT)


def test_failed_reading_blocks_the_practice_until_excluded(client: lec.LocalExtractionClient,
                                                           reader: PracticeReader) -> None:
    job = client.start_job()
    failed_reading(client, reader, job)

    assert client.practice_export_status(NUMBER).unresolved == 1


def test_excluding_a_failed_reading_with_a_reason_unblocks_the_export(client: lec.LocalExtractionClient,
                                                                     reader: PracticeReader, out: Path) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job)

    client.exclude_reading(job, sequence, "Schermata illeggibile, già acquisita prima")

    assert client.export_practice(NUMBER, out).path == out / "pratica-31_v1.xlsx"


def test_excluding_a_timed_out_reading_unblocks_the_export(client: lec.LocalExtractionClient,
                                                           reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job, timed_out=True)
    assert queue_state(client, job, sequence) == "timed_out"

    client.exclude_reading(job, sequence, "Lettura scaduta, vista già acquisita")

    assert client.practice_export_status(NUMBER).complete


def test_excluded_failed_reading_is_not_read_again_after_restart(clients: Clients, reader: PracticeReader) -> None:
    job = clients.current.start_job()
    sequence = failed_reading(clients.current, reader, job)
    clients.current.exclude_reading(job, sequence, "Schermata illeggibile")

    reopened = clients.reopen()

    assert (queue_state(reopened, job, sequence), reopened.practice_export_status(NUMBER).complete) == (
        "excluded", True)


def test_exclusion_of_a_failed_reading_is_signed_in_the_history(client: lec.LocalExtractionClient,
                                                                reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job)

    client.exclude_reading(job, sequence, "Schermata illeggibile")

    assert [(entry.decision, entry.reason, entry.operator) for entry in client.practice_history(NUMBER).decisions] == [
        ("Lettura esclusa", "Schermata illeggibile", OPERATOR)]


def conflicting_note(client: lec.LocalExtractionClient, reader: PracticeReader, job: str) -> int:
    reader.note_conflict = True
    try:
        return capture(client, reader, job, (CREDIT, SEARCH, SEARCH_WIDE, NOTES))[-1]
    finally:
        reader.note_conflict = False


@pytest.mark.parametrize("recovery_only", [False, True])
def test_note_digit_conflict_blocks_export_after_restart(
    clients: Clients, reader: PracticeReader, out: Path, recovery_only: bool,
) -> None:
    job = clients.current.start_job()
    sequence = conflicting_note(clients.current, reader, job)
    restored = clients.reopen(export_only=recovery_only)
    assert queue_state(restored, job, sequence) == "note_conflict"
    with pytest.raises(lec.PracticeExportBlocked):
        restored.export_practice(NUMBER, out, emergency=recovery_only)
    assert not list(out.iterdir())


def test_note_digit_conflict_cannot_be_accepted_as_an_empty_field(
    client: lec.LocalExtractionClient, reader: PracticeReader,
) -> None:
    job = client.start_job()
    sequence = conflicting_note(client, reader, job)
    with pytest.raises(ValueError):
        client.accept_reading(job, sequence, "Campo vuoto")
    assert client.practice_export_status(NUMBER).unresolved == 1


def test_only_a_verified_recapture_replaces_the_conflicting_note(
    client: lec.LocalExtractionClient, reader: PracticeReader, out: Path,
) -> None:
    job = client.start_job()
    sequence = conflicting_note(client, reader, job)
    capture(client, reader, job, (NOTES,), number="32", note_della_richiesta="Altro 5")
    assert queue_state(client, job, sequence) == "note_conflict"
    capture(client, reader, job, (NOTES,), note_della_richiesta="Importo 125")
    assert queue_state(client, job, sequence) == "replaced"
    path = client.export_practice(NUMBER, out).path
    assert data_rows(path)[0]["note_della_richiesta"] == "Importo 125"


def test_incomplete_reading_cannot_be_excluded(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)

    with pytest.raises(ValueError):
        client.exclude_reading(job, sequence, "Importo vuoto in banca")


def test_accepting_an_incomplete_reading_with_a_reason_unblocks_the_export(client: lec.LocalExtractionClient,
                                                                          reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)
    assert client.practice_export_status(NUMBER).unresolved == 1

    client.accept_reading(job, sequence, "Importo vuoto anche in banca")

    assert client.practice_export_status(NUMBER).complete


def test_accepted_reading_keeps_its_fields_and_the_empty_one_is_corrected_by_hand(
        client: lec.LocalExtractionClient, reader: PracticeReader, out: Path) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)
    client.accept_reading(job, sequence, "Importo vuoto anche in banca")

    client.set_correction(job, "pef:31", "importo_euro", "100000")

    [row] = data_rows(client.export_practice(NUMBER, out).path)
    assert (row["n_fido"], row["importo_euro"]) == ("1", "100000")


def test_accepted_reading_stays_accepted_after_restart(clients: Clients, reader: PracticeReader) -> None:
    job = clients.current.start_job()
    sequence = incomplete_reading(clients.current, reader, job)
    clients.current.accept_reading(job, sequence, "Importo vuoto anche in banca")

    reopened = clients.reopen()

    assert (queue_state(reopened, job, sequence), reopened.practice_export_status(NUMBER).complete) == (
        "accepted", True)


def test_acceptance_is_signed_in_the_history(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)

    client.accept_reading(job, sequence, "Importo vuoto anche in banca")

    assert [(entry.decision, entry.reason, entry.operator) for entry in client.practice_history(NUMBER).decisions] == [
        ("Lettura incompleta accettata", "Importo vuoto anche in banca", OPERATOR)]


def test_acceptance_needs_a_reason(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)

    with pytest.raises(ValueError):
        client.accept_reading(job, sequence, "  ")

    assert client.practice_export_status(NUMBER).unresolved == 1


def test_a_failed_reading_cannot_be_accepted(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job)

    with pytest.raises(ValueError):
        client.accept_reading(job, sequence, "Accetto comunque")


# ============================================================
# A withdrawn operator signs nothing (ADR 0057)
# ============================================================


def test_withdrawn_operator_refuses_a_correction(client: lec.LocalExtractionClient, reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")


def test_withdrawn_operator_refuses_restoring_a_correction(client: lec.LocalExtractionClient,
                                                           reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.clear_correction(job, "pef:31", "tipo")


def test_withdrawn_operator_refuses_a_view_decision(client: lec.LocalExtractionClient,
                                                    reader: PracticeReader) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1], reason="Fido non istruito")


def test_withdrawn_operator_refuses_excluding_a_reading(client: lec.LocalExtractionClient,
                                                        reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job)
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.exclude_reading(job, sequence, "Schermata illeggibile")


def test_withdrawn_operator_refuses_accepting_a_reading(client: lec.LocalExtractionClient,
                                                        reader: PracticeReader) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.accept_reading(job, sequence, "Importo vuoto anche in banca")


def test_withdrawn_operator_refuses_excluding_a_session(client: lec.LocalExtractionClient,
                                                        reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.exclude_practice_session(NUMBER, job, "NDG di un'altra pratica")


def test_withdrawn_operator_exports_no_practice(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                out: Path) -> None:
    capture(client, reader, client.start_job())
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.export_practice(NUMBER, out)

    assert list(out.iterdir()) == []


def test_withdrawn_operator_exports_no_session_workbook(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                        tmp_path: Path) -> None:
    legacy = client.start_job()
    reader.ndg = "555"
    sequence = client.ingest_frame(legacy, Image.new("L", (4, 4)), page_type=LEGACY_PAGE)
    wait_published(client, legacy, sequence)
    client.set_operator(None)

    with pytest.raises(lec.OperatorRequired):
        client.export_workbook(legacy, str(tmp_path / "sessione.xlsx"))

    assert not (tmp_path / "sessione.xlsx").exists()


def test_operator_named_again_signs_the_next_correction(client: lec.LocalExtractionClient,
                                                        reader: PracticeReader) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.set_operator(None)
    client.set_operator("Anna Bianchi")

    client.set_correction(job, "pef:31", "tipo", "Mutuo corretto")

    assert client.practice_history(NUMBER).corrections[-1].operator == "Anna Bianchi"


def test_client_never_given_an_operator_misses_none(qapp: QApplication, reader: PracticeReader) -> None:
    opened = lec.LocalExtractionClient(pipeline=reader)
    try:
        assert not opened.operator_missing
    finally:
        opened.shutdown()


# ============================================================
# A version seals and declares the decisions that made it complete (ADR 0057)
# ============================================================


def versioni_rows_under(path: Path, title: str) -> list[tuple[Any, ...]]:
    """The rows of one section of the Versioni sheet: below its title and header, up to the first blank row."""
    book = load_workbook(path)
    try:
        rows = [tuple(row) for row in book["Versioni"].iter_rows(values_only=True)]
    finally:
        book.close()
    start = next(index for index, row in enumerate(rows) if row[0] == title)
    body = []
    for row in rows[start + 2:]:
        if all(cell is None for cell in row):
            break
        body.append(row)
    return body


def test_version_seals_the_accepted_reading(client: lec.LocalExtractionClient, reader: PracticeReader,
                                            out: Path) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)
    client.accept_reading(job, sequence, "Importo vuoto anche in banca")

    client.export_practice(NUMBER, out)

    [version] = client.practice_history(NUMBER).exports
    assert [(entry.decision, entry.reason, entry.operator) for entry in version.decisions] == [
        ("Lettura incompleta accettata", "Importo vuoto anche in banca", OPERATOR)]


def test_version_seals_the_declared_view(client: lec.LocalExtractionClient, reader: PracticeReader,
                                         out: Path) -> None:
    job = client.start_job()
    sequences = capture(client, reader, job, (NOTES, SEARCH, SEARCH_WIDE))
    client.record_navigation_decision(job, "pef:31", CREDIT, "skip", sequences[-1], reason="Fido non istruito")

    client.export_practice(NUMBER, out)

    [version] = client.practice_history(NUMBER).exports
    assert [(entry.subject, entry.decision, entry.reason) for entry in version.decisions] == [
        (CREDIT, "Vista non disponibile", "Fido non istruito")]


def test_sealed_decisions_survive_restart(clients: Clients, reader: PracticeReader, out: Path) -> None:
    job = clients.current.start_job()
    sequence = incomplete_reading(clients.current, reader, job)
    clients.current.accept_reading(job, sequence, "Importo vuoto anche in banca")
    clients.current.export_practice(NUMBER, out)

    reopened = clients.reopen()

    [version] = reopened.practice_history(NUMBER).exports
    assert [entry.reason for entry in version.decisions] == ["Importo vuoto anche in banca"]


def test_decision_taken_after_a_version_stays_out_of_it(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                        out: Path) -> None:
    job = client.start_job()
    capture(client, reader, job)
    client.export_practice(NUMBER, out)
    reader.failing.add(NOTES)
    try:
        sequence = ingest(client, job, NOTES)
    finally:
        reader.failing.clear()
    client.exclude_reading(job, sequence, "Schermata illeggibile")

    client.export_practice(NUMBER, out)

    assert [len(version.decisions) for version in client.practice_history(NUMBER).exports] == [0, 1]


def test_workbook_declares_the_accepted_reading(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                out: Path) -> None:
    job = client.start_job()
    sequence = incomplete_reading(client, reader, job)
    client.accept_reading(job, sequence, "Importo vuoto anche in banca")

    path = client.export_practice(NUMBER, out).path

    assert [row[3:6] for row in versioni_rows_under(path, "Decisioni sulle letture")] == [
        ("Lettura incompleta accettata", "Importo vuoto anche in banca", OPERATOR)]


def test_workbook_declares_the_excluded_reading(client: lec.LocalExtractionClient, reader: PracticeReader,
                                                out: Path) -> None:
    job = client.start_job()
    sequence = failed_reading(client, reader, job)
    client.exclude_reading(job, sequence, "Schermata illeggibile")

    path = client.export_practice(NUMBER, out).path

    assert [row[3:6] for row in versioni_rows_under(path, "Decisioni sulle letture")] == [
        ("Lettura esclusa", "Schermata illeggibile", OPERATOR)]
