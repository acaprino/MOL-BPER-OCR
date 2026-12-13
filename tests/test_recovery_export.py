"""Recover the available workbook with no running GUI or model provider."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PIL import Image

from local_extraction_client import LocalExtractionClient
from recovery_store import RecoveryStore


class _OfflineExtraction:
    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
        if screen_id == "offline":
            raise ConnectionError("synthetic provider unavailable")
        return {"screen_id": screen_id, "_status": "OK", "fields": {
            "ndg": {"value": screen_id, "confidence": 1.0},
            "tipo": {"value": "Originale", "confidence": 1.0},
        }}


def _saved_session(directory: Path, *, finished: bool = False) -> None:
    client = LocalExtractionClient(pipeline=_OfflineExtraction(), recovery_dir=directory)
    pages = ("111", "222") if finished else ("111", "offline", "222")
    try:
        for page in pages:
            client.ingest_frame("synthetic", Image.new("L", (3, 3)), page_type=page)
        deadline = time.monotonic() + 10
        while client.capture_counts("synthetic") != (len(pages), len(pages)):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        client.set_column_label("tipo", "Voce verificata")
        client.set_correction("synthetic", "111", "tipo", "Confermato")
        if not finished:
            client.set_cell_draft("synthetic", "111", "tipo", "Bozza non confermata")
    finally:
        client.shutdown()


def test_offline_export_writes_a_finished_session_with_its_corrections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_export import export_recovery

    source, destination = tmp_path / "source", tmp_path / "output"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    _saved_session(source, finished=True)

    export_recovery(source, destination, operator="Mario Rossi")

    with closing(load_workbook(destination / "sessione-001.xlsx", read_only=True)) as book:
        _, labels, first, _second = list(book.active.values)
    assert (first[0], first[labels.index("Voce verificata")]) == ("111", "Confermato")


def test_offline_export_leaves_an_unfinished_session_to_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, destination = tmp_path / "source", tmp_path / "output"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    _saved_session(source)
    with closing(RecoveryStore(source)) as store:
        before = {key: store.read(key) for key in store.keys()}
    entry = Path(__file__).resolve().parents[1] / "src" / "edge-agent" / "edge_agent.py"
    env = {**os.environ, "EDGE_AGENT_RECOVERY_DIR": str(source),
           "LLM_MODEL": "provider-unavailable", "PYTHON_DOTENV_DISABLED": "1",
           "LLM_API_KEY": "", "OPENAI_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "",
           "QT_QPA_PLATFORM": "absent-on-purpose"}
    run = subprocess.run([sys.executable, str(entry), "--recovery-export", str(destination),
                          "--operatore", "Mario Rossi"],
                         env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert list(destination.glob("*.xlsx")) == []
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Righe senza numero PEF da riprendere: 1" in report
    assert "Fotogrammi da elaborare: 2" in report
    assert "Risultati completati dopo il primo fotogramma in attesa: 1" in report
    assert "Bozza da confermare: presente" in report
    with closing(RecoveryStore(source)) as store:
        assert {key: store.read(key) for key in store.keys()} == before


def test_offline_export_refuses_an_existing_destination(tmp_path: Path) -> None:
    from recovery_export import export_recovery

    destination = tmp_path / "operator"
    destination.mkdir()
    workbook = destination / "sessione-001.xlsx"
    workbook.write_bytes(b"operator workbook")
    with pytest.raises(FileExistsError):
        export_recovery(tmp_path / "absent", destination, operator="Mario Rossi")
    assert workbook.read_bytes() == b"operator workbook"


def test_offline_export_reports_a_reading_that_could_not_be_assigned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_export import export_recovery

    class Reader:
        def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
            if screen_id == "notes":
                return {"fields": {"note_della_richiesta": {"value": "Nota senza testata"}}}
            return {"_practice_number": "31", "_practice_number_source": "dettaglio",
                    "fields": {"ndg": {"value": "111"}}}

    source, destination = tmp_path / "source", tmp_path / "output"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    client = LocalExtractionClient(pipeline=Reader(), recovery_dir=source)
    try:
        image = Image.new("L", (3, 3))
        client.ingest_frame("session", image, page_type="header", practice_view="selection")
        client.ingest_frame("session", image, page_type="notes", practice_view="detail")
        deadline = time.monotonic() + 10
        while client.capture_counts("session") != (2, 2):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        assert any(row.state == "unassigned" for row in client.queue_snapshot().rows)
    finally:
        client.shutdown()

    export_recovery(source, destination, operator="Mario Rossi")

    assert list(destination.glob("*.xlsx")) == []
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Pratica 31 · da riprendere" in report
    assert "Fotogrammi da elaborare: nessuno" in report
    assert "Letture da verificare: 1" in report


def test_offline_export_lists_a_practice_missing_mandatory_views_to_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_export import export_recovery

    from offline_extraction import build_extraction_result

    class Reader:
        def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
            fields = {"ndg": "111", "denominazione": "Cliente sintetico",
                      "ndg_1": "111", "denominazione_1": "Cliente sintetico", "ruolo_1": "Intestatario"}
            return build_extraction_result(screen_id, fields, {}, practice_number="31", practice_source="dettaglio")

    source, destination = tmp_path / "source", tmp_path / "output"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    client = LocalExtractionClient(pipeline=Reader(), recovery_dir=source)
    try:
        client.ingest_frame("session", Image.new("L", (3, 3)), 4, "Elenco Soggetti", practice_view="selection")
        deadline = time.monotonic() + 10
        while client.capture_counts("session") != (1, 1):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        assert not client.export_status("session").incomplete
    finally:
        client.shutdown()

    export_recovery(source, destination, operator="Mario Rossi")

    assert list(destination.glob("*.xlsx")) == []
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Pratica 31 · da riprendere" in report
    assert "Viste obbligatorie da acquisire: " in report and "Note da Richiesta" in report


def test_offline_export_refuses_a_missing_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from recovery_export import export_recovery

    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    directory = tmp_path / "absent"
    with pytest.raises(OSError):
        export_recovery(directory, tmp_path / "export", operator="Mario Rossi")
    assert not directory.exists()


# ============================================================
# Emergency export per PEF practice, with the operator (ADR 0056, 0057)
# ============================================================


class _PracticeReader:
    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
        return {"_practice_number": "31", "_practice_number_source": "dettaglio", "_status": "OK",
                "fields": {"ndg": {"value": "111", "confidence": 1.0},
                           "note_della_richiesta": {"value": "Nota", "confidence": 1.0}}}


def _saved_practice(directory: Path) -> None:
    client = LocalExtractionClient(pipeline=_PracticeReader(), recovery_dir=directory)
    try:
        client.ingest_frame("session", Image.new("L", (3, 3)), page_type="Note da Richiesta", practice_view="detail")
        deadline = time.monotonic() + 10
        while client.capture_counts("session") != (1, 1):
            assert time.monotonic() < deadline
            time.sleep(0.01)
    finally:
        client.shutdown()


@pytest.fixture
def practice_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    source = tmp_path / "source"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    _saved_practice(source)
    return source


@pytest.fixture
def complete_source(qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An archive holding practice 31 with every mandatory view read."""
    from test_practice_export import PracticeReader, capture

    source = tmp_path / "complete"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(source))
    reader = PracticeReader()
    client = LocalExtractionClient(pipeline=reader, recovery_dir=source, operator="Mario Rossi")
    try:
        capture(client, reader, client.start_job())
    finally:
        reader.release.set()
        client.shutdown()
    return source


def test_emergency_export_writes_a_complete_version_of_a_finished_practice(complete_source: Path,
                                                                           tmp_path: Path) -> None:
    from recovery_export import export_recovery

    export_recovery(complete_source, tmp_path / "output", operator="Mario Rossi")

    with closing(load_workbook(tmp_path / "output" / "pratica-31_v1.xlsx")) as book:
        assert book.sheetnames == ["Dati Estratti", "Versioni"]


def test_emergency_export_writes_nothing_for_an_unfinished_practice(practice_source: Path, tmp_path: Path) -> None:
    from recovery_export import export_recovery

    export_recovery(practice_source, tmp_path / "output", operator="Mario Rossi")

    assert list((tmp_path / "output").glob("*.xlsx")) == []


def test_emergency_summary_lists_an_unfinished_practice_to_resume(practice_source: Path, tmp_path: Path) -> None:
    from recovery_export import export_recovery

    export_recovery(practice_source, tmp_path / "output", operator="Mario Rossi")

    report = (tmp_path / "output" / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Pratica 31 · da riprendere" in report


def test_emergency_summary_names_operator(practice_source: Path, tmp_path: Path) -> None:
    from recovery_export import export_recovery

    export_recovery(practice_source, tmp_path / "output", operator="Mario Rossi")

    assert "Operatore: Mario Rossi" in (tmp_path / "output" / "riepilogo.txt").read_text(encoding="utf-8-sig")


def test_emergency_version_is_signed_by_the_operator(complete_source: Path, tmp_path: Path) -> None:
    from recovery_export import export_recovery

    export_recovery(complete_source, tmp_path / "output", operator="Mario Rossi")

    client = LocalExtractionClient(recovery_dir=complete_source, export_only=True, operator="Altro Operatore")
    try:
        [entry] = client.practice_history("31").exports
    finally:
        client.shutdown()
    assert (entry.kind, entry.operator) == ("completo", "Mario Rossi")


def test_emergency_export_falls_back_to_unregistered_copy(complete_source: Path, tmp_path: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    from recovery_export import export_recovery

    def full_disk(self: RecoveryStore, changes: Any) -> None:
        raise OSError("disco pieno")

    monkeypatch.setattr(RecoveryStore, "commit", full_disk)

    export_recovery(complete_source, tmp_path / "output", operator="Mario Rossi")

    [book] = (tmp_path / "output").glob("pratica-31_non-registrata_*.xlsx")
    assert "PARZIALE" not in book.name
    report = (tmp_path / "output" / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert f"versione non registrata: archivio non scrivibile · {book.name}" in report


def test_recovery_export_requires_operatore(tmp_path: Path) -> None:
    import edge_agent

    destination = tmp_path / "output"

    assert edge_agent._recovery_command(["--recovery-export", str(destination)]) == 2
    assert not destination.exists()


def test_recovery_export_rejects_blank_operatore(tmp_path: Path) -> None:
    import edge_agent

    destination = tmp_path / "output"

    assert edge_agent._recovery_command(["--recovery-export", str(destination), "--operatore", "  "]) == 2
    assert not destination.exists()


def test_recovery_export_accepts_operatore_first(practice_source: Path, tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    import edge_agent

    monkeypatch.setenv("EDGE_AGENT_RECOVERY_DIR", str(practice_source))
    destination = tmp_path / "output"

    assert edge_agent._recovery_command(["--operatore", "Mario  Rossi", "--recovery-export", str(destination)]) == 0
    assert "Operatore: Mario Rossi" in (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
