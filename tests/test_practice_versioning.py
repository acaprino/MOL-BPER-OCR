"""One versioned Excel per practice from all its sessions, with an append-only ledger (ADR 0056, 0057)."""

from __future__ import annotations

from contextlib import closing
import hashlib
from pathlib import Path

import pytest
from openpyxl import load_workbook

import local_extraction_client as lec
from practice_ledger import LedgerError
from practice_versioning_fixture import (
    NOTES, OPERATOR, SECOND_OPERATOR, NoteReader, capture, capture_practice, client, unblock,
)
from recovery_store import RecordExistsError, RecoveryError, RecoveryStore


@pytest.fixture
def backup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "backup"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(directory))
    return directory


def _cell(path: str | Path, label: str, sheet: str = "Dati Estratti") -> object:
    book = load_workbook(path, read_only=True)
    try:
        rows = list(book[sheet].values)
        return rows[2][rows[1].index(label)]
    finally:
        book.close()


def _rows(path: str | Path, sheet: str) -> list[list[object]]:
    book = load_workbook(path, read_only=True)
    try:
        return [[cell for cell in row if cell is not None] for row in book[sheet].values]
    finally:
        book.close()


# ------------------------------------------------------------------ one Excel per practice


def test_the_practice_workbook_takes_each_view_from_the_latest_session(tmp_path: Path) -> None:
    reader = NoteReader()
    agent = client(reader)
    try:
        first, second = agent.start_job(), agent.start_job()
        capture_practice(agent, first, 31)
        reader.note = "Nota seconda sessione"
        capture(agent, second, 31, NOTES, "detail")
        unblock(agent, "31")

        receipt = agent.export_practice("31", tmp_path)

        assert Path(receipt.path).name == "pratica-31_v1.xlsx"
        assert _cell(receipt.path, "Note della richiesta") == "Nota seconda sessione"
        assert _cell(receipt.path, "RUOLO 1") == "Intestatario"
    finally:
        agent.shutdown()


def test_a_complete_export_is_refused_while_mandatory_views_are_missing(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)

        with pytest.raises(lec.PracticeIncompleteError) as refused:
            agent.export_practice("31", tmp_path)

        assert "Vista obbligatoria da acquisire: Gestione Fidi e Garanzie." in refused.value.status.blockers
        assert not list(tmp_path.glob("*.xlsx"))
    finally:
        agent.shutdown()


def test_a_view_declared_unavailable_unblocks_the_complete_export(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)

        unblock(agent, "31")

        assert agent.practice_status("31").complete
        receipt = agent.export_practice("31", tmp_path)
        unavailable = _rows(receipt.path, "Versioni")
        assert ["Gestione Fidi e Garanzie", "Vista non prevista per la pratica sintetica", "Mario Rossi"] in [
            row[:3] for row in unavailable]
    finally:
        agent.shutdown()


def test_a_view_cannot_be_declared_unavailable_without_a_reason() -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)
        view = agent.practice_status("31").missing_views[0]

        with pytest.raises(ValueError):
            agent.declare_view_unavailable("31", view, "   ")

        assert view in agent.practice_status("31").missing_views
    finally:
        agent.shutdown()


def test_a_partial_export_needs_a_reason(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)

        with pytest.raises(ValueError):
            agent.export_practice("31", tmp_path, partial_reason=" ")

        assert agent.practice_versions("31") == ()
    finally:
        agent.shutdown()


def test_a_partial_export_is_versioned_and_marked_inside_the_file(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)

        receipt = agent.export_practice("31", tmp_path, partial_reason="Fidi non ancora caricati")

        book = load_workbook(receipt.path, read_only=True)
        try:
            assert book.sheetnames == ["Dati Estratti", "Stato export", "Versioni"]
            assert "PARZIALE" in book.properties.keywords
            assert book.properties.title == "pef:31:v1"
        finally:
            book.close()
        assert ["Motivo dell'export parziale", "Fidi non ancora caricati"] in _rows(receipt.path, "Stato export")
        assert agent.practice_versions("31")[0].kind == "parziale"
    finally:
        agent.shutdown()


# ------------------------------------------------------------------ versions


def test_each_export_takes_the_next_version_and_lists_the_changed_fields(tmp_path: Path) -> None:
    reader = NoteReader()
    agent = client(reader)
    try:
        job = agent.start_job()
        capture_practice(agent, job, 31)
        unblock(agent, "31")
        agent.export_practice("31", tmp_path)
        agent.set_operator(SECOND_OPERATOR)
        reader.note = "Nota aggiornata"
        capture(agent, agent.start_job(), 31, NOTES, "detail")

        receipt = agent.export_practice("31", tmp_path)

        assert (receipt.version, receipt.changed) == (2, ("note_della_richiesta",))
        rows = _rows(receipt.path, "Versioni")
        assert ["v2", "Note della richiesta", "Nota prima sessione", "Nota aggiornata"] in rows
        history = [row for row in rows if row and row[0] in {"v1", "v2"} and len(row) > 4]
        assert [(row[0], row[2]) for row in history] == [("v1", "Mario Rossi"), ("v2", "Giulia Verdi")]
    finally:
        agent.shutdown()


def test_the_workbook_properties_carry_version_export_id_and_archive(tmp_path: Path, backup: Path) -> None:
    agent = client(NoteReader(), tmp_path / "recovery")
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")

        receipt = agent.export_practice("31", tmp_path)

        book = load_workbook(receipt.path, read_only=True)
        try:
            properties = book.properties
            assert properties.title == "pef:31:v1"
            assert properties.identifier == receipt.export_id
            assert agent._store.identity in properties.subject
        finally:
            book.close()
    finally:
        agent.shutdown()


def test_a_confirmed_version_records_the_sha256_of_the_file(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")

        receipt = agent.export_practice("31", tmp_path)

        [version] = agent.practice_versions("31")
        assert version.outcome == "confermato"
        assert version.sha256 == hashlib.sha256(Path(receipt.path).read_bytes()).hexdigest()
    finally:
        agent.shutdown()


def test_an_existing_file_is_never_overwritten(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")
        occupied = tmp_path / "pratica-31_v1.xlsx"
        occupied.write_bytes(b"file dell'operatore")

        with pytest.raises(FileExistsError):
            agent.export_practice("31", tmp_path)

        assert occupied.read_bytes() == b"file dell'operatore"
        assert agent.practice_versions("31") == ()
    finally:
        agent.shutdown()


def test_a_failed_write_leaves_a_gap_that_the_history_explains(tmp_path: Path) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")

        with pytest.raises(OSError):
            agent.export_practice("31", tmp_path / "missing-directory")
        receipt = agent.export_practice("31", tmp_path)

        assert receipt.version == 2
        assert [(item.version, item.outcome) for item in agent.practice_versions("31")] == [
            (1, "fallito"), (2, "confermato")]
    finally:
        agent.shutdown()


def test_versions_and_acquisition_numbers_survive_a_restart(tmp_path: Path, backup: Path) -> None:
    recovery = tmp_path / "recovery"
    agent = client(NoteReader(), recovery)
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")
        agent.export_practice("31", tmp_path)
        numbers = [(entry.data["sequence"], entry.data["g"]) for entry in agent.practice_history("31")
                   if entry.kind == "acquisizione"]
    finally:
        agent.shutdown()

    reopened = client(NoteReader(), recovery)
    try:
        assert [(entry.data["sequence"], entry.data["g"]) for entry in reopened.practice_history("31")
                if entry.kind == "acquisizione"] == numbers == [(0, 1), (1, 2)]
        assert reopened.export_practice("31", tmp_path).version == 2
    finally:
        reopened.shutdown()


# ------------------------------------------------------------------ sessions, corrections, ledger


def test_an_excluded_session_leaves_the_practice_until_it_is_readmitted(tmp_path: Path) -> None:
    reader = NoteReader()
    agent = client(reader)
    try:
        first, second = agent.start_job(), agent.start_job()
        capture_practice(agent, first, 31)
        reader.note = "Nota di un altro cliente"
        capture(agent, second, 31, NOTES, "detail")

        agent.exclude_session("31", second, "NDG diverso tra le sessioni")
        assert agent.practice_record("31").fields["note_della_richiesta"]["value"] == "Nota prima sessione"

        agent.readmit_session("31", second)
        assert agent.practice_record("31").fields["note_della_richiesta"]["value"] == "Nota di un altro cliente"
        kinds = [entry.kind for entry in agent.practice_history("31")]
        assert kinds[-2:] == ["sessione_esclusa", "sessione_riammessa"]
    finally:
        agent.shutdown()


def test_a_correction_enters_the_ledger_with_the_value_before_and_after() -> None:
    agent = client(NoteReader())
    try:
        job = agent.start_job()
        capture_practice(agent, job, 31)

        agent.set_correction(job, "pef:31", "note_della_richiesta", "Nota corretta")

        entry = agent.practice_history("31")[-1]
        assert (entry.kind, entry.operator) == ("correzione", "Mario Rossi")
        assert (entry.data["before"], entry.data["after"]) == ("Nota prima sessione", "Nota corretta")
    finally:
        agent.shutdown()


def test_a_newer_reading_that_contradicts_a_correction_is_reported() -> None:
    reader = NoteReader()
    agent = client(reader)
    try:
        first = agent.start_job()
        capture_practice(agent, first, 31)
        agent.set_correction(first, "pef:31", "note_della_richiesta", "Nota corretta")
        reader.note = "Nota riletta"
        capture(agent, agent.start_job(), 31, NOTES, "detail")

        [contradiction] = agent.practice_status("31").contradictions

        assert (contradiction.corrected, contradiction.read) == ("Nota corretta", "Nota riletta")
    finally:
        agent.shutdown()


def test_the_log_names_the_changed_fields_but_never_their_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")
        capsys.readouterr()

        agent.export_practice("31", tmp_path)

        log = capsys.readouterr().out
        assert "pratica=31" in log and "operatore=Mario Rossi" in log and "note_della_richiesta" in log
        assert "Nota prima sessione" not in log and "Vista non prevista" not in log
    finally:
        agent.shutdown()


def test_the_store_refuses_to_replace_or_delete_a_ledger_record(tmp_path: Path) -> None:
    with closing(RecoveryStore(tmp_path / "recovery")) as store:
        store.insert("ledger/31/00000001", b"first")

        with pytest.raises(RecordExistsError):
            store.insert("ledger/31/00000001", b"second")
        with pytest.raises(RecoveryError):
            store.put("ledger/31/00000001", b"second")
        with pytest.raises(RecoveryError):
            store.delete("ledger/31/00000001")

        assert store.read("ledger/31/00000001") == b"first"


def test_a_ledger_with_a_removed_entry_is_refused_at_load(tmp_path: Path, backup: Path) -> None:
    recovery = tmp_path / "recovery"
    agent = client(NoteReader(), recovery)
    try:
        capture_practice(agent, agent.start_job(), 31)
    finally:
        agent.shutdown()
    with closing(RecoveryStore(recovery, backup)) as store:
        store._write("ledger/31/00000001", None)  # tampering outside the public API

    with pytest.raises(OSError) as refused:
        client(NoteReader(), recovery)

    assert isinstance(refused.value.__cause__, LedgerError)


def test_an_export_the_archive_cannot_record_is_written_unregistered_and_reconciled_at_restart(
    tmp_path: Path, backup: Path,
) -> None:
    recovery = tmp_path / "recovery"
    agent = client(NoteReader(), recovery)
    try:
        capture_practice(agent, agent.start_job(), 31)
        unblock(agent, "31")
        agent.recovery_problem = "Archivio di recupero non disponibile."

        with pytest.raises(lec.LedgerUnavailableError):
            agent.export_practice("31", tmp_path)
        receipt = agent.export_practice("31", tmp_path, unregistered=True)

        assert receipt.version is None
        assert Path(receipt.path).name.startswith("pratica-31_non-registrato-")
        book = load_workbook(receipt.path, read_only=True)
        try:
            assert "NON REGISTRATO" in book.properties.keywords
        finally:
            book.close()
    finally:
        agent.shutdown()

    reopened = client(NoteReader(), recovery)
    try:
        entry = reopened.practice_history("31")[-1]
        assert entry.kind == "export_non_registrato"
        assert entry.data["export_id"] == receipt.export_id
        assert reopened.export_practice("31", tmp_path).version == 1
    finally:
        reopened.shutdown()


def test_a_restored_archive_records_the_restore_in_each_practice(tmp_path: Path, backup: Path) -> None:
    from recovery_history import create_snapshot, restore_snapshot

    recovery = tmp_path / "recovery"
    agent = client(NoteReader(), recovery)
    try:
        capture_practice(agent, agent.start_job(), 31)
    finally:
        agent.shutdown()
    snapshot = create_snapshot(recovery / "sessions.sqlite3", backup)
    restored = tmp_path / "restored"
    restore_snapshot(snapshot, restored)

    reopened = client(NoteReader(), restored, operator=SECOND_OPERATOR)
    try:
        entry = reopened.practice_history("31")[-1]
        assert (entry.kind, entry.operator, entry.data["snapshot"]) == ("ripristino", "Giulia Verdi", snapshot.name)
    finally:
        reopened.shutdown()


def test_a_capture_is_refused_without_an_operator_when_one_is_required() -> None:
    agent = client(NoteReader(), operator=None, require_operator=True)
    try:
        with pytest.raises(RuntimeError):
            capture(agent, agent.start_job(), 31, NOTES, "detail")
    finally:
        agent.shutdown()


def test_rows_without_a_practice_number_keep_the_session_workbook(tmp_path: Path) -> None:
    from offline_extraction import build_extraction_result

    class Legacy(NoteReader):
        def extract_from_image(self, image: object, name: str) -> dict:
            return build_extraction_result(name, {"ndg": "555", "note_della_richiesta": "Solo NDG"}, {})

    agent = client(Legacy())
    try:
        job = agent.start_job()
        from PIL import Image
        agent.ingest_frame(job, Image.new("L", (3, 3)), 9, NOTES)
        import time
        deadline = time.monotonic() + 5
        while agent.capture_counts(job)[1] < 1 and time.monotonic() < deadline:
            time.sleep(0.01)

        assert agent.numbered_practices(job) == ()
        assert agent.export_workbook(job, str(tmp_path / "sessione.xlsx")) == 1
    finally:
        agent.shutdown()


def test_operator_is_recorded_on_each_acquisition() -> None:
    agent = client(NoteReader())
    try:
        capture_practice(agent, agent.start_job(), 31)

        entries = [entry for entry in agent.practice_history("31") if entry.kind == "acquisizione"]

        assert {(entry.operator, entry.windows_user) for entry in entries} == {(OPERATOR.name, OPERATOR.windows_user)}
    finally:
        agent.shutdown()
