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
from operator_identity import Operator
from recovery_store import RecoveryStore

OPERATOR = Operator("Anna Bianchi", "BANCA\\abianchi")


class _OfflineExtraction:
    def extract_from_image(self, image: Image.Image, screen_id: str) -> dict[str, Any]:
        if screen_id == "offline":
            raise ConnectionError("synthetic provider unavailable")
        return {"screen_id": screen_id, "_status": "OK", "fields": {
            "ndg": {"value": screen_id, "confidence": 1.0},
            "tipo": {"value": "Originale", "confidence": 1.0},
        }}


def _saved_session(directory: Path) -> None:
    client = LocalExtractionClient(pipeline=_OfflineExtraction(), recovery_dir=directory)
    try:
        for page in ("111", "offline", "222"):
            client.ingest_frame("synthetic", Image.new("L", (3, 3)), page_type=page)
        deadline = time.monotonic() + 10
        while client.capture_counts("synthetic") != (3, 3):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        client.set_column_label("tipo", "Voce verificata")
        client.set_correction("synthetic", "111", "tipo", "Confermato")
        client.set_cell_draft("synthetic", "111", "tipo", "Bozza non confermata")
    finally:
        client.shutdown()


def test_offline_export_keeps_the_ordered_prefix_and_leaves_the_session_recoverable(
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
                          "--operatore", "Anna  Bianchi"],
                         env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    books = list(destination.glob("*.xlsx"))
    assert len(books) == 1 and "PARZIALE" in books[0].stem
    with closing(load_workbook(books[0], read_only=True)) as book:
        _, labels, row = list(book.active.values)
        assert row[0] == "111"
        assert row[labels.index("Voce verificata")] == "Confermato"
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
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
        export_recovery(tmp_path / "absent", destination, OPERATOR)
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

    export_recovery(source, destination, OPERATOR)

    # The numbered practice has its own versioned workbook; no row is left for a session workbook.
    assert sorted(path.name for path in destination.glob("*.xlsx")) == ["pratica-31_v1.xlsx"]
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Pratica 31 — PARZIALE" in report
    assert "Fotogrammi da elaborare: nessuno" in report
    assert "Letture da verificare: 1" in report


def test_offline_export_marks_a_practice_missing_mandatory_views_as_partial(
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

    export_recovery(source, destination, OPERATOR)

    workbook = destination / "pratica-31_v1.xlsx"
    report = (destination / "riepilogo.txt").read_text(encoding="utf-8-sig")
    assert "Pratica 31 — PARZIALE" in report
    assert "Vista obbligatoria da acquisire: Note da Richiesta." in report
    with closing(load_workbook(workbook, read_only=True)) as book:
        assert book.sheetnames == ["Dati Estratti", "Stato export", "Versioni"]
        assert "PARZIALE" in book.properties.keywords and "EMERGENZA" in book.properties.keywords


def test_offline_export_refuses_a_missing_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from recovery_export import export_recovery

    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    directory = tmp_path / "absent"
    with pytest.raises(OSError):
        export_recovery(directory, tmp_path / "export", OPERATOR)
    assert not directory.exists()


def test_offline_export_needs_a_declared_operator(tmp_path: Path) -> None:
    entry = Path(__file__).resolve().parents[1] / "src" / "edge-agent" / "edge_agent.py"
    env = {**os.environ, "EDGE_AGENT_RECOVERY_DIR": str(tmp_path / "source"), "QT_QPA_PLATFORM": "absent-on-purpose"}
    run = subprocess.run([sys.executable, str(entry), "--recovery-export", str(tmp_path / "output")],
                         env=env, capture_output=True, text=True, timeout=60)
    assert run.returncode == 2
    assert "--operatore" in run.stderr
    assert not (tmp_path / "output").exists()
