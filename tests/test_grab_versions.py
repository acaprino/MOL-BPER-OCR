"""Numbered OCR grabs g1, g2, ... per PEF practice across sessions (ADR 0057)."""

from __future__ import annotations

import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from PyQt6.QtWidgets import QApplication

import app_paths
import local_extraction_client as lec
from operator_identity import display_operator
from practice_versions import GrabEvent, encode_event, ledger_key
from recovery_history import restore_snapshot
from recovery_store import RecoveryStore
from session_frames import json_bytes
from test_practice_export import (
    ALL_VIEWS, CREDIT, NOTES, NUMBER, OPERATOR, SELECTION, Clients, PracticeReader, capture, unverified_note,
)

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")


@pytest.fixture
def reader() -> PracticeReader:
    held = PracticeReader()
    yield held
    held.release.set()


@pytest.fixture
def recovery(tmp_path: Path) -> Path:
    return tmp_path / "recovery"


@pytest.fixture
def clients(qapp: QApplication, reader: PracticeReader, recovery: Path) -> Clients:
    opened = Clients(reader, recovery)
    yield opened
    opened.current.shutdown()


def _grabs(client: lec.LocalExtractionClient, number: str = NUMBER) -> list[tuple[int, int, str]]:
    return [(entry.g, entry.sequence, entry.outcome) for entry in client.practice_history(number).grabs]


def _wait_outcome(client: lec.LocalExtractionClient, g: int, outcome: str) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if any(entry.g == g and entry.outcome == outcome for entry in client.practice_history(NUMBER).grabs):
            return
        time.sleep(0.01)
    pytest.fail(f"g{g} never read {outcome!r}: {_grabs(client)}")


# ============================================================
# Stores left by builds before the grab numbering
# ============================================================


def _reading(sequence: int, number: str, page: str, *, opens: bool, context: int) -> dict[str, Any]:
    return {
        "screen_id": page, "_status": "OK", "fields": {"ndg": {"value": "123", "confidence": 1.0}},
        "_practice_number": number, "_practice_number_source": "dettaglio",
        "_practice_view": "selection" if opens else "detail", "_capture_context": context,
        "_capture_practice": None if opens else number, "_page_type": page, "_page_no": 0,
        "_page_confidence": 1.0, "_capture_sequence": sequence,
    }


def _old_store(directory: Path, sessions: dict[str, tuple[int, list[str]]],
               pages: dict[str, Sequence[str]] | None = None) -> None:
    """Sessions of an older build: [ordinal, local time] records and results without capture time.

    Each session lists the practice numbers it read, one reading each; a new number opens its file.
    `pages` gives, per number, the views its consecutive readings show (default: subjects, then notes).
    """
    store = RecoveryStore(directory, backup_directory=app_paths.backup_dir())
    try:
        for job, (ordinal, numbers) in sessions.items():
            store.put(f"session/{job}", json_bytes([ordinal, f"2026-12-0{ordinal}T09:14:00"]))
            context, previous = 0, None
            for sequence, number in enumerate(numbers):
                opens = number != previous
                context = sequence if opens else context
                views = (pages or {}).get(number)
                page = views[sequence - context] if views else SELECTION if opens else NOTES
                reading = _reading(sequence, number, page, opens=opens, context=context)
                store.put(f"frame/{job}/{sequence}", b"R1\n" + json_bytes(reading))
                previous = number
    finally:
        store.close()


def _store_keys(directory: Path, backup: Path | None = None) -> list[str]:
    store = RecoveryStore(directory, backup_directory=backup)
    try:
        return store.keys()
    finally:
        store.close()


# ============================================================
# Numbering
# ============================================================


def test_grabs_numbered_in_capture_order(clients: Clients, reader: PracticeReader) -> None:
    capture(clients.current, reader, clients.current.start_job(), (CREDIT, NOTES))

    assert [(g, sequence) for g, sequence, _ in _grabs(clients.current)] == [(1, 0), (2, 1), (3, 2)]


def test_grabs_of_a_later_session_follow_the_earlier_ones(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, (NOTES,))
    capture(client, reader, second, (NOTES,))

    assert [(entry.g, entry.session.split(" · ")[0]) for entry in client.practice_history(NUMBER).grabs] == [
        (1, "Sessione 1"), (2, "Sessione 1"), (3, "Sessione 2"), (4, "Sessione 2")]


def test_grab_records_capture_time_and_operator(clients: Clients, reader: PracticeReader) -> None:
    capture(clients.current, reader, clients.current.start_job(), ())

    grab, = clients.current.practice_history(NUMBER).grabs

    assert (grab.operator, grab.legacy, grab.captured_at.endswith("+00:00")) == (OPERATOR, False, True)


def test_grab_numbers_survive_restart(clients: Clients, reader: PracticeReader) -> None:
    capture(clients.current, reader, clients.current.start_job(), (CREDIT, NOTES))
    before = _grabs(clients.current)

    reopened = clients.reopen()

    assert _grabs(reopened) == before


def test_grab_assignment_is_logged(clients: Clients, reader: PracticeReader,
                                   capsys: pytest.CaptureFixture[str]) -> None:
    capture(clients.current, reader, clients.current.start_job(), ())

    assert ("[ACQUISIZIONE] pratica 31 g1 · Sessione 1 seq 0 · vista Elenco Soggetti · operatore Mario Rossi"
            in capsys.readouterr().out)


def test_excluded_reading_keeps_its_number(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    job = client.start_job()
    sequence = unverified_note(client, reader, job)

    client.exclude_reading(job, sequence, "Nota di un'altra scheda")

    assert _grabs(client) == [(1, 0, "inclusa"), (2, sequence, "esclusa dall'operatore")]


def test_failed_reading_is_numbered_as_non_riuscita(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    reader.failing = {NOTES}
    capture(client, reader, client.start_job(), (NOTES,))

    assert _grabs(client) == [(1, 0, "inclusa"), (2, 1, "non riuscita")]


def test_failed_reading_keeps_number_after_retry(clients: Clients, reader: PracticeReader) -> None:
    reader.failing = {NOTES}
    capture(clients.current, reader, clients.current.start_job(), (NOTES,))
    reader.failing = set()

    reopened = clients.reopen()

    _wait_outcome(reopened, 2, "inclusa")
    assert [(g, sequence) for g, sequence, _ in _grabs(reopened)] == [(1, 0), (2, 1)]


def test_reattributed_reading_keeps_old_number(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    job = client.start_job()
    capture(client, reader, job, (NOTES,), number="42")
    client.shutdown()
    # An earlier build had attributed the note to practice 31.
    store = RecoveryStore(clients.recovery, backup_directory=app_paths.backup_dir())
    try:
        store.put(ledger_key(NUMBER, 0), encode_event(GrabEvent(
            at="2026-12-09T08:00:00.000000+00:00", operator=None, g=1, job=job, sequence=1, session=1,
            page=NOTES, captured_at=None, legacy=True)))
    finally:
        store.close()

    reopened = clients.reopen()

    assert (_grabs(reopened), [g for g, sequence, _ in _grabs(reopened, "42") if sequence == 1]) == (
        [(1, 1, "attribuita alla pratica 42")], [2])


def test_grabs_of_an_excluded_session_read_session_excluded(clients: Clients, reader: PracticeReader) -> None:
    client = clients.current
    first, second = client.start_job(), client.start_job()
    capture(client, reader, first, ())
    capture(client, reader, second, ())

    client.exclude_practice_session(NUMBER, second, "Sessione del cliente sbagliato")

    assert [outcome for _, _, outcome in _grabs(client)] == ["inclusa", "sessione esclusa"]


def test_export_lists_included_grabs(clients: Clients, reader: PracticeReader, tmp_path: Path) -> None:
    client = clients.current
    capture(client, reader, client.start_job())

    client.export_practice(NUMBER, tmp_path)

    assert client.practice_history(NUMBER).exports[0].grabs == (1, 2, 3, 4, 5)


def test_grab_lists_the_exports_that_included_it(clients: Clients, reader: PracticeReader, tmp_path: Path) -> None:
    client = clients.current
    capture(client, reader, client.start_job())
    client.export_practice(NUMBER, tmp_path)
    client.export_practice(NUMBER, tmp_path)

    assert {entry.exports for entry in client.practice_history(NUMBER).grabs} == {(1, 2)}


# ============================================================
# Migration of an existing store
# ============================================================


def test_migration_numbers_legacy_sessions_by_ordinal(qapp: QApplication, recovery: Path,
                                                      reader: PracticeReader) -> None:
    _old_store(recovery, {"zeta": (1, [NUMBER, NUMBER]), "alfa": (2, [NUMBER, NUMBER])})

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR)
    try:
        grabs = client.practice_history(NUMBER).grabs
    finally:
        client.shutdown()

    assert [(entry.g, entry.session.split(" · ")[0], entry.sequence, entry.legacy, entry.operator)
            for entry in grabs] == [(1, "Sessione 1", 0, True, None), (2, "Sessione 1", 1, True, None),
                                    (3, "Sessione 2", 0, True, None), (4, "Sessione 2", 1, True, None)]


def test_migration_snapshot_precedes_the_numbering(qapp: QApplication, recovery: Path, reader: PracticeReader,
                                                   isolated_edge_backup: Path, tmp_path: Path) -> None:
    _old_store(recovery, {"zeta": (1, [NUMBER])})

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR)
    client.shutdown()

    earliest = sorted((isolated_edge_backup / "history").glob("snapshot-*"))[0]
    restore_snapshot(earliest, tmp_path / "restored")
    keys = _store_keys(tmp_path / "restored")
    assert ("session/zeta" in keys, [key for key in keys if key.startswith("practice/")]) == (True, [])


def test_migration_is_logged(qapp: QApplication, recovery: Path, reader: PracticeReader,
                             capsys: pytest.CaptureFixture[str]) -> None:
    _old_store(recovery, {"zeta": (1, [NUMBER, "42"]), "alfa": (2, [NUMBER])})

    lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR).shutdown()

    assert "[MIGRAZIONE] 2 sessioni · 2 pratiche · 3 acquisizioni numerate" in capsys.readouterr().out


def test_export_only_numbers_only_the_exported_practice(qapp: QApplication, recovery: Path,
                                                        tmp_path: Path) -> None:
    # Practice 31 shows every mandatory view: only a finished practice is exported (ADR 0058).
    _old_store(recovery, {"zeta": (1, [NUMBER] * len(ALL_VIEWS) + ["42"])}, pages={NUMBER: ALL_VIEWS})

    offline = lec.LocalExtractionClient(recovery_dir=recovery, export_only=True, operator=OPERATOR)
    try:
        offline.export_practice(NUMBER, tmp_path, emergency=True)
    finally:
        offline.shutdown()

    keys = _store_keys(recovery, app_paths.backup_dir())
    assert ([key for key in keys if key.startswith("practice/31/")] != [],
            [key for key in keys if key.startswith("practice/42/")]) == (True, [])


def test_legacy_session_label_has_date_and_unrecorded_operator(qapp: QApplication, recovery: Path,
                                                               reader: PracticeReader) -> None:
    _old_store(recovery, {"zeta": (1, [NUMBER])})

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR)
    try:
        label = client.session_label("zeta")
        session, = client.practice_sessions(NUMBER)
    finally:
        client.shutdown()

    assert (label, display_operator(session.ref.operator)) == ("Sessione 1 · 01/12/2026 09:14", "non registrato")


# ============================================================
# A restored archive records the restore in every practice (ADR 0057)
# ============================================================


def _restored(recovery: Path, reader: PracticeReader, tmp_path: Path) -> Path:
    from recovery_history import create_snapshot

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=recovery, operator=OPERATOR)
    try:
        capture(client, reader, client.start_job())
        primary, replica = client._store.primary_path, client._store.replica_directory
    finally:
        client.shutdown()
    snapshot = create_snapshot(primary, replica)
    restore_snapshot(snapshot, tmp_path / "restored")
    return snapshot


def test_first_start_after_a_restore_records_it(qapp: QApplication, recovery: Path, reader: PracticeReader,
                                                isolated_edge_backup: Path, tmp_path: Path) -> None:
    snapshot = _restored(recovery, reader, tmp_path)

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "restored", operator="Anna Bianchi")
    try:
        [decision] = [entry for entry in client.practice_history(NUMBER).decisions if entry.scope == "archivio"]
    finally:
        client.shutdown()

    assert (decision.decision, decision.operator) == (f"Archivio ripristinato dalla copia {snapshot.name}",
                                                      "Anna Bianchi")


def test_restore_is_recorded_once(qapp: QApplication, recovery: Path, reader: PracticeReader,
                                  isolated_edge_backup: Path, tmp_path: Path) -> None:
    _restored(recovery, reader, tmp_path)
    for _ in range(2):
        lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "restored", operator=OPERATOR).shutdown()

    client = lec.LocalExtractionClient(pipeline=reader, recovery_dir=tmp_path / "restored", operator=OPERATOR)
    try:
        restores = [entry for entry in client.practice_history(NUMBER).decisions if entry.scope == "archivio"]
    finally:
        client.shutdown()

    assert len(restores) == 1
