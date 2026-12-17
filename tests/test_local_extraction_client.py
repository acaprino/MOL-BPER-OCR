"""Async behavior tests for LocalExtractionClient with an injected fake pipeline."""

import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import pytest

# Must be set before importing extraction.config (read at import time).
os.environ.setdefault("LLM_API_KEY", "test-key")

from PIL import Image
from PyQt6.QtCore import QCoreApplication

import app_paths
import local_extraction_client as lec
from excel_export import build_columns
from openpyxl import load_workbook
from capture_navigation import CaptureNavigation
from page_registry import PageRegistry
from practice_consolidation import consolidate


class FakePipeline:
    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict:
        time.sleep(0.2)  # simulate slow VLM work
        return {
            "screen_id": screen_id,
            "fields": {"ndg": {"value": "123", "confidence": 1.0}},
            "_status": "OK",
        }


class BrokenPipeline:
    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict:
        raise RuntimeError("VLM down")


def _app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _wait_for(condition, app: QCoreApplication, timeout: float = 5.0) -> None:
    deadline = time.time() + timeout
    while not condition() and time.time() < deadline:
        app.processEvents()
        time.sleep(0.01)


def test_ingest_frame_returns_immediately_and_result_arrives_async() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    queued: list = []
    got: list = []
    client.frame_queued.connect(lambda job, page: queued.append((job, page)))
    client.result_ready.connect(lambda job, result: got.append((job, result)))

    img = Image.new("RGB", (10, 10))
    t0 = time.time()
    client.ingest_frame("job1", img, page_no=5, page_type="Gestione Fidi e Garanzie")
    assert time.time() - t0 < 0.15  # ben sotto i 0.2s del fake: non ha atteso l'estrazione
    assert queued == [("job1", "Gestione Fidi e Garanzie")]

    _wait_for(lambda: got, app)
    assert got and got[0][0] == "job1"
    result = got[0][1]
    assert result["_page_type"] == "Gestione Fidi e Garanzie"
    assert result["_page_no"] == 5
    assert result["screen_id"] == "Gestione Fidi e Garanzie"  # no .title() mangling
    assert client.get_results("job1")[0]["_status"] == "OK"
    client.shutdown()


def test_header_signature_reaches_the_published_result() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    try:
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="Fidi",
                            practice_view="selection", header_signature="hs1.sintetica")
        _wait_for(lambda: client.get_results("job"), app)
        assert client.get_results("job")[0]["_header_signature"] == "hs1.sintetica"
    finally:
        client.shutdown()


def test_pipeline_error_produces_error_result() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=BrokenPipeline())
    got: list = []
    client.result_ready.connect(lambda job, result: got.append(result))
    client.ingest_frame("job2", Image.new("RGB", (10, 10)), page_no=1, page_type="Elenco Soggetti")
    _wait_for(lambda: got, app)
    assert got[0]["_status"] == "ERROR"
    assert "VLM down" in got[0]["_error"]
    client.shutdown()


def test_shutdown_stops_accepting_work() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    client.shutdown()
    _wait_for(lambda: client.pending_extractions() == 0, app, timeout=2.0)
    assert client.pending_extractions() == 0


class ControlledPipeline:
    """Gate the external extraction boundary while using the real worker pool."""

    def __init__(self, replies: dict[str, dict[str, Any] | Exception]) -> None:
        self.replies = replies
        self.started = {name: threading.Event() for name in replies}
        self.release = {name: threading.Event() for name in replies}

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        self.started[screen_id].set()
        if not self.release[screen_id].wait(timeout=5.0):
            raise TimeoutError(f"Test did not release {screen_id}")
        reply = self.replies[screen_id]
        if isinstance(reply, Exception):
            raise reply
        return {"screen_id": screen_id, "fields": reply, "_status": "OK"}

    def release_all(self) -> None:
        for event in self.release.values():
            event.set()


def _field(value: str) -> dict[str, Any]:
    return {"value": value, "confidence": 1.0}


@pytest.mark.parametrize("bad_field", [
    {"value": "123", "confidence": "unreadable"},
    {"value": "123", "confidence": 1.01},
    {"value": "123", "confidence": -0.01},
    {"value": "123", "confidence": True},
    {"value": ["123"], "confidence": 1.0},
    {"value": {"ndg": "123"}, "confidence": 1.0},
])
def test_unusable_reader_fields_leave_the_slot_recoverable_without_blocking_the_next_page(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, bad_field: dict,
) -> None:
    pipeline = ScriptedPipeline({
        "bad": {"ndg": bad_field},
        "next": {"ndg": _field("456")},
    })
    directory = tmp_path / "session"
    client = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=directory)
    try:
        for name in ("bad", "next"):
            client.ingest_frame("job", Image.new("L", (2, 2)), page_type=name)
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        assert [r["_status"] for r in client.get_results("job")] == ["ERROR", "OK"]
        assert client.get_practices("job")[0].ndg == "456"
    finally:
        client.shutdown()
    restored = lec.LocalExtractionClient(pipeline=FakePipeline(), recovery_dir=directory)
    try:
        _wait_for(lambda: restored.frames_in_progress() == 0, qapp)
        assert [r.ndg for r in restored.get_practices("job")] == ["123", "456"]
    finally:
        restored.shutdown()


def test_edge_job_limit_leaves_later_captures_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 2)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    pipeline = ControlledPipeline({"first": {}, "next": {}})
    client = lec.LocalExtractionClient(pipeline=pipeline)
    try:
        for page in pipeline.replies:
            client.ingest_frame("job", Image.new("L", (2, 2)), page_type=page)
        assert pipeline.started["first"].wait(2)
        assert not pipeline.started["next"].wait(0.25)
        assert client.pending_extractions() == 1
        pipeline.release["first"].set()
        assert pipeline.started["next"].wait(2)
    finally:
        pipeline.release_all()
        client.shutdown()


def test_merge_notifications_publish_stable_rows_after_a_gap_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 3)
    pipeline = ControlledPipeline({
        "first": {"ndg": _field("111")}, "second": {"ndg": _field("222")},
        "note": {"note_della_richiesta": _field("signed")},
    })
    client = lec.LocalExtractionClient(pipeline=pipeline)
    app = _app()
    snapshots = []
    done = []
    try:
        client.practices_updated.connect(lambda job: snapshots.append(client.get_practices(job)))
        client.result_ready.connect(lambda job, result: done.append(result["screen_id"]))
        for page in pipeline.replies:
            client.ingest_frame("job", Image.new("L", (2, 2)), page_type=page)
        for page in ("first", "note", "second"):
            pipeline.release[page].set()
            _wait_for(lambda: page in done, app)
            assert page in done
            if page == "note":
                assert len(snapshots) == 1
        assert len(snapshots) == 2
        first, second = snapshots[-1]
        assert first is snapshots[0][0]
        assert second.source_pages == ("second", "note")
        assert second.fields["note_della_richiesta"]["value"] == "signed"
        client.set_correction("job", "222", "note_della_richiesta", "verified")
        assert client.get_practices("job")[1].fields["note_della_richiesta"]["value"] == "verified"
        assert second.fields["note_della_richiesta"]["value"] == "signed"
    finally:
        pipeline.release_all()
        client.shutdown()


@pytest.mark.parametrize("delayed_page", ["second-practice", "anonymous-note"])
def test_out_of_order_completions_preserve_practice_assignment(
    monkeypatch: pytest.MonkeyPatch, delayed_page: str
) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 3)
    app = _app()
    pipeline = ControlledPipeline({
        "first-practice": {"ndg": _field("111")},
        "second-practice": {"ndg": _field("222")},
        "anonymous-note": {"note_della_richiesta": _field("Note from capture")},
    })
    client = lec.LocalExtractionClient(pipeline=pipeline)
    completions: list[str] = []
    client.result_ready.connect(lambda job, result: completions.append(result["screen_id"]))
    pages = ["first-practice", delayed_page]
    pages.append("anonymous-note" if delayed_page == "second-practice" else "second-practice")
    try:
        for page in pages:
            client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type=page)
        assert all(event.wait(timeout=2.0) for event in pipeline.started.values())

        pipeline.release[pages[0]].set()
        _wait_for(lambda: pages[0] in completions, app)
        pipeline.release[pages[2]].set()
        _wait_for(lambda: pages[2] in completions, app)
        assert completions == [pages[0], pages[2]]

        visible = client.get_results("job")
        assert [result["screen_id"] for result in visible] == [pages[0]]
        assert client.practice_count("job") == 1
        assert consolidate(visible)[0].fields["note_della_richiesta"]["value"] is None

        pipeline.release[delayed_page].set()
        _wait_for(lambda: len(completions) == 3, app)
        results = client.get_results("job")
        assert [result["screen_id"] for result in results] == pages
        assert client.practice_count("job") == 2
        records = {record.ndg: record for record in consolidate(results)}
        note_owner = "222" if delayed_page == "second-practice" else "111"
        other_practice = "111" if note_owner == "222" else "222"
        assert records[note_owner].fields["note_della_richiesta"]["value"] == "Note from capture"
        assert records[other_practice].fields["note_della_richiesta"]["value"] is None
    finally:
        pipeline.release_all()
        client.shutdown()


def test_slow_job_does_not_delay_another_jobs_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 2)
    app = _app()
    pipeline = ControlledPipeline({"slow": {"ndg": _field("111")}, "fast": {"ndg": _field("222")}})
    client = lec.LocalExtractionClient(pipeline=pipeline)
    completions: list[tuple[str, dict[str, Any]]] = []
    client.result_ready.connect(lambda job, result: completions.append((job, result)))
    try:
        slow_sequence = client.ingest_frame("slow-job", Image.new("RGB", (10, 10)), page_type="slow")
        fast_sequence = client.ingest_frame("fast-job", Image.new("RGB", (10, 10)), page_type="fast")
        assert all(event.wait(timeout=2.0) for event in pipeline.started.values())
        pipeline.release["fast"].set()
        _wait_for(lambda: completions, app)
        assert client.get_results("slow-job") == []
        assert client.get_results("fast-job")[0]["fields"]["ndg"]["value"] == "222"
        assert slow_sequence == fast_sequence == 0
        assert completions[0][1]["_capture_sequence"] == fast_sequence
    finally:
        pipeline.release_all()
        client.shutdown()


def test_error_completion_releases_the_following_ordered_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 2)
    app = _app()
    pipeline = ControlledPipeline({"broken": RuntimeError("VLM down"), "next": {"ndg": _field("222")}})
    client = lec.LocalExtractionClient(pipeline=pipeline)
    completions: list[dict[str, Any]] = []
    client.result_ready.connect(lambda job, result: completions.append(result))
    try:
        first_sequence = client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="broken")
        next_sequence = client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="next")
        assert all(event.wait(timeout=2.0) for event in pipeline.started.values())
        pipeline.release["next"].set()
        _wait_for(lambda: completions, app)
        assert client.get_results("job") == []
        pipeline.release["broken"].set()
        _wait_for(lambda: len(completions) == 2, app)
        results = client.get_results("job")
        assert [result["_status"] for result in results] == ["ERROR", "OK"]
        assert [result["_capture_sequence"] for result in results] == [first_sequence, next_sequence] == [0, 1]
        assert completions[-1]["_capture_sequence"] == first_sequence
    finally:
        pipeline.release_all()
        client.shutdown()


def test_rejected_ingest_does_not_emit_frame_queued() -> None:
    _app()
    client = lec.LocalExtractionClient(pipeline=BrokenPipeline())
    queued: list[tuple[str, str]] = []
    client.frame_queued.connect(lambda job, page: queued.append((job, page)))
    client.shutdown()
    with pytest.raises(RuntimeError, match="stopped"):
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="rejected")
    assert queued == []
    assert client.get_results("job") == []


def test_log_write_error_does_not_block_ordered_results(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    completions: list[dict[str, Any]] = []
    client.result_ready.connect(lambda job, result: completions.append(result))

    def broken_output(*args: Any, **kwargs: Any) -> None:
        raise OSError("Log output unavailable")

    monkeypatch.setattr(lec, "print", broken_output, raising=False)
    try:
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="first")
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_type="next")
        _wait_for(lambda: len(completions) == 2, app)
        results = client.get_results("job")
        assert [result["screen_id"] for result in results] == ["first", "next"]
        assert [result["_status"] for result in results] == ["OK", "OK"]
        assert all(result["fields"]["ndg"]["value"] == "123" for result in results)
        assert len(completions) == 2
    finally:
        client.shutdown()


def test_results_since_returns_only_the_published_results_after_the_cursor() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline({"p1": {"ndg": _field("123")}}))
    try:
        job = client.start_job()
        for _ in range(3):
            _ingest(client, job, "p1", app)

        assert [r["_capture_sequence"] for r in client.results_since(job, 1)] == [1, 2]
        assert client.results_since(job, 3) == []
    finally:
        client.shutdown()


# ============================================================
# Operator corrections, shared labels, export and unexported tracking
# ============================================================


class ScriptedPipeline:
    """Replies per page type with scripted fields (the extraction boundary)."""

    def __init__(self, replies: dict[str, dict[str, Any]]) -> None:
        self.replies = replies

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        return {"screen_id": screen_id, "fields": self.replies[screen_id], "_status": "OK"}


def _ingest(client: lec.LocalExtractionClient, job: str, page: str, app: QCoreApplication) -> None:
    """Queue one frame and wait until its result is published."""
    before = len(client.get_results(job))
    client.ingest_frame(job, Image.new("RGB", (10, 10)), page_type=page)
    _wait_for(lambda: len(client.get_results(job)) > before, app)


def _client_with_practice(app: QCoreApplication, **extra: dict[str, Any]) -> tuple[lec.LocalExtractionClient, str]:
    replies = {"p1": {"ndg": _field("123"), "tipo": _field("BPI Mutui")}, **extra}
    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline(replies))
    job = client.start_job()
    _ingest(client, job, "p1", app)
    return client, job


def _cell(path: str, schema_key: str, row: int = 3) -> Any:
    column = [c.schema_key for c in build_columns()].index(schema_key) + 1
    return load_workbook(path).active.cell(row=row, column=column)


def test_set_correction_cleans_the_text() -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_correction(job, "123", "tipo", "  Mu\x00tuo\x07 ")
    assert client.get_corrections(job) == {"123": {"tipo": "Mutuo"}}
    client.set_correction(job, "123", "tipo", "")
    assert client.get_corrections(job) == {"123": {"tipo": None}}
    client.set_correction(job, "123", "tipo", "x" * 40000)
    assert len(client.get_corrections(job)["123"]["tipo"]) == 32767
    client.shutdown()


def test_set_correction_normalizes_the_ndg() -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_correction(job, "012.123", "tipo", "Mutuo")
    assert client.get_corrections(job) == {"12123": {"tipo": "Mutuo"}}
    client.shutdown()


@pytest.mark.parametrize("ndg, key", [("123", "ndg"), ("123", "boh"), ("n/d", "tipo")])
def test_set_correction_refuses_ndg_unknown_fields_and_unreadable_ndg(ndg: str, key: str) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    with pytest.raises(ValueError):
        client.set_correction(job, ndg, key, "x")
    client.shutdown()


def test_corrections_are_per_session_and_returned_as_copies() -> None:
    app = _app()
    client, job1 = _client_with_practice(app)
    job2 = client.start_job()
    _ingest(client, job2, "p1", app)
    client.set_correction(job1, "123", "tipo", "Mutuo")
    assert client.get_corrections(job2) == {}
    client.get_corrections(job1)["123"]["tipo"] = "tampered"
    assert client.get_corrections(job1) == {"123": {"tipo": "Mutuo"}}
    client.clear_correction(job1, "123", "tipo")
    assert client.get_corrections(job1) == {}
    client.shutdown()


def test_export_workbook_writes_corrections_and_shared_labels(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_correction(job, "123", "tipo", "Mutuo")
    client.set_column_label("tipo", "Tipo pratica")
    path = str(tmp_path / "out.xlsx")
    assert client.export_workbook(job, path) == 1
    assert _cell(path, "tipo").value == "Mutuo"
    assert _cell(path, "tipo", row=2).value == "Tipo pratica"
    assert client.get_column_labels() == {"tipo": "Tipo pratica"}
    client.shutdown()


def test_complete_export_recovers_after_a_verified_retry_of_the_same_view(tmp_path: Path) -> None:
    # The views the installed workflow requires, each with the fields it requires (ADR 0056).
    required = {
        "Elenco Soggetti": {"ndg_1": "123", "denominazione_1": "Cliente", "ruolo_1": "Intestatario"},
        "Gestione Fidi e Garanzie": {"n_fido": "1", "descrizione": "Mutuo", "importo_euro": "100000"},
        "Note da Richiesta": {"note_della_richiesta": "Nota recuperata"},
        "Risultato ricerca": {"denominazione": "Cliente", "tipo": "BPI Mutui", "stato": "Aperta"},
        "Risultato ricerca - Colonne estese": {"creazione": "01/12/2026"},
    }

    class Reader:
        def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
            value = img.getpixel((0, 0))
            if value == 0:
                raise TimeoutError("synthetic timeout")
            fields = {"ndg": _field("123"), **{key: _field(text) for key, text in required[screen_id].items()}}
            source = "elenco" if screen_id.startswith("Risultato ricerca") else "dettaglio"
            return {"_status": "OK", "_practice_number": str(value),
                    "_practice_number_source": source, "fields": fields}

    app = _app()
    client = lec.LocalExtractionClient(pipeline=Reader())
    try:
        job = client.start_job()

        def read(page: str, pixel: int, view: str) -> None:
            sequence = client.ingest_frame(job, Image.new("L", (3, 3), pixel), page_type=page, practice_view=view)
            _wait_for(lambda: len(client.get_results(job)) > sequence, app)
            assert len(client.get_results(job)) > sequence

        read("Elenco Soggetti", 31, "selection")
        read("Note da Richiesta", 0, "detail")
        read("Elenco Soggetti", 42, "selection")
        read("Elenco Soggetti", 31, "selection")
        read("Gestione Fidi e Garanzie", 31, "detail")
        read("Risultato ricerca", 31, "list")
        read("Risultato ricerca - Colonne estese", 31, "list")
        with pytest.raises(lec.PracticeExportBlocked) as blocked:
            client.export_practice("31", tmp_path)
        assert blocked.value.status.unresolved == 1

        read("Note da Richiesta", 31, "detail")

        receipt = client.export_practice("31", tmp_path)
        assert receipt.path.name == "pratica-31_v1.xlsx"
        assert "31" not in client.unexported_practices()
        assert _cell(str(receipt.path), "note_della_richiesta").value == "Nota recuperata"
    finally:
        client.shutdown()


def test_the_session_export_refuses_pending_readings(tmp_path: Path) -> None:
    app = _app()
    pipeline = ControlledPipeline({"first": {"ndg": _field("123")}, "second": {"ndg": _field("456")}})
    client = lec.LocalExtractionClient(pipeline=pipeline)
    try:
        job = client.start_job()
        client.ingest_frame(job, Image.new("RGB", (10, 10)), page_type="first")
        client.ingest_frame(job, Image.new("RGB", (10, 10)), page_type="second")
        pipeline.release["first"].set()
        _wait_for(lambda: client.get_results(job), app)
        output = tmp_path / "sessione.xlsx"

        with pytest.raises(lec.ExportPendingError):
            client.export_workbook_with_status(job, str(output))
        assert not output.exists()
    finally:
        pipeline.release_all()
        client.shutdown()


def test_a_complete_export_holds_only_the_data_sheet(tmp_path: Path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    output = tmp_path / "completa.xlsx"
    try:
        client.export_workbook(job, str(output))

        assert load_workbook(output).sheetnames == ["Dati Estratti"]
    finally:
        client.shutdown()


def test_desktop_dispatch_keeps_waiting_captures_outside_the_serial_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app()
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "4")
    started, release, second_read = threading.Event(), threading.Event(), threading.Event()

    def read(service: lec.ExtractionService, image: Image.Image, name: str, **kwargs: Any) -> dict[str, Any]:
        if name == "first":
            started.set()
            assert release.wait(5)
        else:
            second_read.set()
        return {"screen_id": name, "_status": "OK", "fields": {"ndg": _field("123")}}

    monkeypatch.setattr(lec.ExtractionService, "read", read)
    client = lec.LocalExtractionClient()
    job = client.start_job()
    image = Image.new("L", (8, 8))
    try:
        client.ingest_frame(job, image, page_type="first")
        assert started.wait(5)
        client.ingest_frame(job, image, page_type="second")

        assert not second_read.wait(0.1)
        assert next(row.state for row in client.queue_snapshot().rows if row.sequence == 1) == "queued"
        release.set()
        assert second_read.wait(5)
        _wait_for(lambda: len(client.get_results(job)) == 2, app)
        assert [row["screen_id"] for row in client.get_results(job)] == ["first", "second"]
    finally:
        release.set()
        client.shutdown()


def test_another_shot_cannot_replace_a_named_timeout_without_a_verified_owner() -> None:
    class Reader:
        def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
            if image.getpixel((0, 0)) == 0:
                raise TimeoutError("Synthetic deadline")
            return {"_practice_number": "42", "_practice_number_source": "dettaglio",
                    "fields": {"ndg": _field("100"), "note_della_richiesta": _field("Nota della 42")}}

    app = _app()
    client = lec.LocalExtractionClient(pipeline=Reader())
    job = client.start_job()
    try:
        client.ingest_frame(job, Image.new("L", (8, 8), 0), 9, "Note da Richiesta", practice_view="selection")
        _wait_for(lambda: len(client.get_results(job)) == 1, app)
        client.ingest_frame(job, Image.new("L", (8, 8), 1), 9, "Note da Richiesta", practice_view="detail")
        _wait_for(lambda: len(client.get_results(job)) == 2, app)

        assert [row.practice_number for row in client.get_practices(job)] == ["42"]
        assert client.export_status(job).unresolved == 1
    finally:
        client.shutdown()


def test_recovered_session_keeps_its_process_when_the_installed_workflow_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    app = _app()
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    archive = tmp_path / "archive"
    pipeline = ScriptedPipeline({"header": {"ndg": _field("123")}})
    client = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=archive)
    job = client.start_job()
    original = client.workflow
    image = Image.new("RGB", (10, 10))
    try:
        client.ingest_frame(job, image, page_type="header", practice_view="selection")
        _wait_for(lambda: len(client.get_results(job)) == 1, app)
    finally:
        client.shutdown()

    monkeypatch.setattr(lec, "load_installed_workflow", lambda: replace(original, id="other-process"))
    recovered = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=archive)
    try:
        row, = recovered.get_results(job)
        assert (row["_process_id"], row["_process_revision"]) == (original.id, original.revision)
        with pytest.raises(ValueError, match="altro processo"):
            recovered.ingest_frame(job, image, page_type="header", practice_view="selection")
        assert len(recovered.queue_snapshot().rows) == 1
    finally:
        recovered.shutdown()


def test_a_pending_frame_is_checked_against_the_fields_required_at_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    app = _app()
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    archive = tmp_path / "archive"
    started, release = threading.Event(), threading.Event()
    page = "Elenco Soggetti"

    class Reader:
        def extract_from_image(self, image: Image.Image, name: str) -> dict[str, Any]:
            started.set()
            release.wait(5)
            return {"_practice_number": "31", "_practice_number_source": "dettaglio",
                    "fields": {"ndg": _field("100"), "denominazione": _field("Cliente sintetico")}}

    client = lec.LocalExtractionClient(pipeline=Reader(), recovery_dir=archive)
    original = client.workflow
    job = client.start_job()
    try:
        client.ingest_frame(job, Image.new("RGB", (10, 10)), 4, page, practice_view="selection")
        assert started.wait(5)
    finally:
        client.shutdown()
        release.set()

    applications = tuple(
        replace(application, steps=tuple(replace(step, required_fields=()) for step in application.steps))
        for application in original.applications
    )
    new = replace(original, revision=original.revision + 1, applications=applications)
    monkeypatch.setattr(lec, "load_installed_workflow", lambda: new)
    recovered = lec.LocalExtractionClient(pipeline=Reader(), recovery_dir=archive)
    try:
        _wait_for(lambda: len(recovered.get_results(job)) == 1, app)
        assert recovered.export_status(job).unresolved == 1
        assert recovered.queue_snapshot().rows[0].state == "incomplete"
    finally:
        recovered.shutdown()


@pytest.mark.parametrize("typed", ["=1+1", "+5", "-300,50", "@x"])
def test_formula_like_corrections_are_exported_as_inert_text(tmp_path, typed: str) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_correction(job, "123", "tipo", typed)
    path = str(tmp_path / "out.xlsx")
    client.export_workbook(job, path)
    cell = _cell(path, "tipo")
    assert (cell.data_type, cell.value) == ("s", typed)
    client.shutdown()


def test_correction_with_control_characters_exports_without_error(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_correction(job, "123", "tipo", "\x00a\x1fb")
    path = str(tmp_path / "out.xlsx")
    client.export_workbook(job, path)
    assert _cell(path, "tipo").value == "ab"
    client.shutdown()


def test_job_is_unexported_until_exported_and_again_after_a_change(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app, p2={"ndg": _field("123"), "stato": _field("Aperta")})
    assert client.unexported_jobs() == [job]
    client.export_workbook(job, str(tmp_path / "a.xlsx"))
    assert client.unexported_jobs() == []
    _ingest(client, job, "p2", app)
    assert client.unexported_jobs() == [job]
    client.export_workbook(job, str(tmp_path / "b.xlsx"))
    client.set_correction(job, "123", "tipo", "Mutuo")
    assert client.unexported_jobs() == [job]
    client.shutdown()


def test_reverting_a_correction_restores_the_exported_state(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.export_workbook(job, str(tmp_path / "a.xlsx"))
    client.set_correction(job, "123", "tipo", "Mutuo")
    assert client.unexported_jobs() == [job]
    client.clear_correction(job, "123", "tipo")
    assert client.unexported_jobs() == []
    client.shutdown()


def test_error_only_job_is_never_unexported() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=BrokenPipeline())
    job = client.start_job()
    _ingest(client, job, "p1", app)
    assert client.get_results(job)[0]["_status"] == "ERROR"
    assert client.unexported_jobs() == []
    client.shutdown()


def test_session_labels_number_sessions_in_order_of_their_first_frame() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    first, second = client.start_job(), client.start_job()
    _ingest(client, first, "p1", app)
    _ingest(client, second, "p1", app)
    assert re.fullmatch(r"Sessione 1 · \d\d/\d\d/\d{4} \d\d:\d\d", client.session_label(first))
    assert client.session_label(second).startswith("Sessione 2 · ")
    client.shutdown()


# ============================================================
# Final-review fixes: frames in progress, labels
# ============================================================


class BlockingPipeline:
    """Answers at once, except the page 'slow', which waits until released."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        if screen_id == "slow":
            self.started.set()
            self.release.wait(timeout=5.0)
        return {"screen_id": screen_id, "fields": {"ndg": _field("123"), "tipo": _field("BPI Mutui")}, "_status": "OK"}


def test_frames_in_progress_counts_frames_a_worker_already_picked_up() -> None:
    app = _app()
    pipeline = BlockingPipeline()
    client = lec.LocalExtractionClient(pipeline=pipeline)
    job = client.start_job()
    assert client.frames_in_progress() == 0
    client.ingest_frame(job, Image.new("RGB", (10, 10)), page_type="slow")
    assert pipeline.started.wait(5.0)
    assert client.pending_extractions() == 0  # the queue is empty: the frame is inside the pipeline
    assert client.frames_in_progress() == 1
    pipeline.release.set()
    _wait_for(lambda: client.get_results(job), app)
    assert client.frames_in_progress() == 0
    client.shutdown()


def test_set_column_label_is_cleaned_and_validated() -> None:
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    client.set_column_label("tipo", "  Tip\x07o ")
    assert client.get_column_labels() == {"tipo": "Tipo"}
    client.set_column_label("tipo", "")
    assert client.get_column_labels() == {}
    with pytest.raises(ValueError):
        client.set_column_label("boh", "x")
    client.shutdown()


def test_a_formula_like_label_is_exported_as_inert_text(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_column_label("tipo", "=1+1")
    path = str(tmp_path / "out.xlsx")
    client.export_workbook(job, path)
    cell = _cell(path, "tipo", row=2)
    assert (cell.data_type, cell.value) == ("s", "=1+1")
    client.shutdown()


def test_a_label_with_control_characters_does_not_break_the_export(tmp_path) -> None:
    app = _app()
    client, job = _client_with_practice(app)
    client.set_column_label("tipo", "\x07Tipo")
    path = str(tmp_path / "out.xlsx")
    client.export_workbook(job, path)
    assert _cell(path, "tipo", row=2).value == "Tipo"
    client.shutdown()


def test_a_start_without_frames_does_not_consume_a_session_number() -> None:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=FakePipeline())
    client.start_job()  # Avvia then Ferma with no frame in between
    real = client.start_job()
    _ingest(client, real, "p1", app)
    assert re.fullmatch(r"Sessione 1 · \d\d/\d\d/\d{4} \d\d:\d\d", client.session_label(real))
    client.shutdown()


def test_practice_count_counts_practices_with_content_only() -> None:
    app = _app()
    client, job = _client_with_practice(app)
    assert client.practice_count(job) == 1
    broken = lec.LocalExtractionClient(pipeline=BrokenPipeline())
    broken_job = broken.start_job()
    _ingest(broken, broken_job, "p1", app)
    assert broken.practice_count(broken_job) == 0
    client.shutdown()
    broken.shutdown()


# ============================================================
# Gestione Fidi views read from the text (ADR 0050)
# ============================================================

PAGE_NAMES = {page.order: page.name for page in PageRegistry.load(app_paths.templates_dir() / "prompts.json").pages}


class TextViewPipeline:
    """A reader that reports the Gestione Fidi view its text shows, or fails."""

    def __init__(self, reading: dict[str, Any] | Exception) -> None:
        self.reading = reading

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict:
        if isinstance(self.reading, Exception):
            raise self.reading
        return {"screen_id": screen_id, "fields": {"ndg": _field("123")}, "_status": "OK", **self.reading}


def _read_fidi_frame(pipeline: Any, *, view_from_text: bool = True) -> tuple[str, int]:
    app = _app()
    client = lec.LocalExtractionClient(pipeline=pipeline)
    try:
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_no=5, page_type=PAGE_NAMES[5],
                            **({"view_from_text": True} if view_from_text else {}))
        _wait_for(lambda: client.get_results("job"), app)
        [result] = client.get_results("job")
        return result["_page_type"], result["_page_no"]
    finally:
        client.shutdown()


def test_a_fidi_frame_takes_the_view_its_text_shows() -> None:
    assert _read_fidi_frame(TextViewPipeline({"_fidi_view": "screen 8"})) == (PAGE_NAMES[8], 8)


@pytest.mark.parametrize("number", ["3I", ["31"], "３１"])
def test_invalid_practice_identity_fails_before_it_can_enter_the_ledger(number: object) -> None:
    reader = TextViewPipeline({"_practice_number": number, "_practice_number_source": "dettaglio"})
    client = lec.LocalExtractionClient(pipeline=reader)
    try:
        client.ingest_frame("job", Image.new("L", (2, 2)), page_no=4, page_type=PAGE_NAMES[4],
                            practice_view="selection")
        _wait_for(lambda: client.get_results("job"), _app())
        [result] = client.get_results("job")
        assert result["_status"] == "ERROR"
        assert not result.get("_practice_number")
        assert not client.get_practices("job")
    finally:
        client.shutdown()


def test_a_manual_fidi_capture_keeps_the_chosen_view() -> None:
    reading = TextViewPipeline({"_fidi_view": "screen 8"})

    assert _read_fidi_frame(reading, view_from_text=False) == (PAGE_NAMES[5], 5)


@pytest.mark.parametrize("reading", [
    RuntimeError("lettore fermo"), {}, {"_fidi_view": "screen 3"}, {"_fidi_view": "screen 12"},
    {"_fidi_view": "screen 8", "fields": {"ndg": {"value": "123", "confidence": float("nan")}}},
    {"_fidi_view": "screen 8", "_status": "ERROR"},
], ids=["failed", "without-text-view", "outside-fidi", "unknown", "rejected-fields", "reader-error"])
def test_a_fidi_frame_keeps_its_view_without_a_fidi_text_view(reading: dict[str, Any] | Exception) -> None:
    assert _read_fidi_frame(TextViewPipeline(reading)) == (PAGE_NAMES[5], 5)


def test_a_fidi_frame_keeps_its_view_when_the_page_catalog_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app_paths, "templates_dir", lambda: tmp_path)

    assert _read_fidi_frame(TextViewPipeline({"_fidi_view": "screen 8"})) == (PAGE_NAMES[5], 5)


def test_a_saved_fidi_frame_takes_the_view_its_text_shows(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication,
) -> None:
    client = lec.LocalExtractionClient(pipeline=TextViewPipeline({"_fidi_view": "screen 7"}),
                                       recovery_dir=tmp_path / "session")
    try:
        client.ingest_frame("job", Image.new("L", (2, 2)), page_no=5, page_type=PAGE_NAMES[5], view_from_text=True)
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        assert [(r["_page_type"], r["_page_no"]) for r in client.get_results("job")] == [(PAGE_NAMES[7], 7)]
    finally:
        client.shutdown()


def test_a_fidi_frame_read_after_a_restart_takes_the_view_its_text_shows(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication,
) -> None:
    directory = tmp_path / "session"
    client = lec.LocalExtractionClient(pipeline=BrokenPipeline(), recovery_dir=directory)
    try:
        client.ingest_frame("job", Image.new("L", (2, 2)), page_no=5, page_type=PAGE_NAMES[5], view_from_text=True)
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
    finally:
        client.shutdown()
    restored = lec.LocalExtractionClient(pipeline=TextViewPipeline({"_fidi_view": "screen 7"}),
                                         recovery_dir=directory)
    try:
        _wait_for(lambda: restored.frames_in_progress() == 0, qapp)
        assert [(r["_page_type"], r["_page_no"]) for r in restored.get_results("job")] == [(PAGE_NAMES[7], 7)]
    finally:
        restored.shutdown()


# ============================================================
# Elenco Pratiche views read from the text (ADR 0050)
# ============================================================


def _read_elenco_frame(
    reading: dict[str, Any], *, captured_as: int = 1, view_from_text: bool = True, practice_view: str | None = None,
) -> tuple[dict[str, Any], str]:
    """The published reading of a frame captured as an Elenco view, and the page of its row in Coda."""
    app = _app()
    client = lec.LocalExtractionClient(pipeline=TextViewPipeline(reading))
    try:
        client.ingest_frame("job", Image.new("RGB", (10, 10)), page_no=captured_as, page_type=PAGE_NAMES[captured_as],
                            **({"view_from_text": True} if view_from_text else {}),
                            **({"practice_view": practice_view} if practice_view else {}))
        _wait_for(lambda: client.get_results("job"), app)
        [result] = client.get_results("job")
        return result, client.queue_snapshot().rows[0].page
    finally:
        client.shutdown()


@pytest.mark.parametrize("view", [1, 2, 3])
def test_an_elenco_frame_takes_the_view_its_text_shows(view: int) -> None:
    result, _row = _read_elenco_frame({"_elenco_view": f"screen {view}"})

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[view], view)


def test_coda_shows_the_elenco_view_the_text_names() -> None:
    _result, row = _read_elenco_frame({"_elenco_view": "screen 3"})

    assert row == PAGE_NAMES[3]


def test_a_manual_elenco_capture_keeps_the_chosen_view() -> None:
    result, _row = _read_elenco_frame({"_elenco_view": "screen 3"}, captured_as=2, view_from_text=False)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[2], 2)


@pytest.mark.parametrize("reading", [
    {}, {"_elenco_view": "screen 8"}, {"_fidi_view": "screen 8"}, {"_elenco_view": "screen 2", "_status": "ERROR"},
], ids=["without-text-view", "outside-elenco", "fidi-view-only", "reader-error"])
def test_an_elenco_frame_keeps_its_view_without_an_elenco_text_view(reading: dict[str, Any]) -> None:
    result, _row = _read_elenco_frame(reading)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[1], 1)


def test_an_elenco_frame_whose_text_names_no_view_is_left_to_review() -> None:
    result, _row = _read_elenco_frame({})

    assert result["_unresolved_view"] is True


def test_a_fidi_frame_ignores_the_elenco_view_of_its_reading() -> None:
    # The reader reports both views for every frame: only the one of the page the frame was captured as counts.
    reading = TextViewPipeline({"_elenco_view": "screen 2", "_fidi_view": "screen 8"})

    assert _read_fidi_frame(reading) == (PAGE_NAMES[8], 8)


@pytest.mark.parametrize(("view", "missing"), [
    ("screen 1", ["denominazione", "tipo", "stato"]),
    ("screen 2", []),
    ("screen 3", ["evidenze", "tooltip_evidenze_b"]),
])
def test_an_elenco_frame_requires_the_fields_of_the_view_its_text_shows(view: str, missing: list[str]) -> None:
    reading = {"_elenco_view": view, "fields": {"ndg": _field("123"), "creazione": _field("09/09/2025")}}

    result, _row = _read_elenco_frame(reading, practice_view="list")

    assert result["_missing_required_fields"] == missing


# ============================================================
# Page read from the text (ADR 0050)
# ============================================================


def _shows(page: str | None, phase: str | None = "Istruttoria") -> dict[str, Any]:
    """What the reader says a screen shows (screen_identity.py), as it reports it with a reading."""
    return {"_screen": {"application": "bper-pef", "page": page, "phase": phase}}


def test_a_frame_takes_the_page_its_text_shows() -> None:
    result, row = _read_elenco_frame(_shows("screen 9"), captured_as=4)

    assert (result["_page_type"], result["_page_no"], row) == (PAGE_NAMES[9], 9, PAGE_NAMES[9])
    assert result["_unresolved_view"] is False


def test_a_frame_whose_text_shows_gestione_fidi_takes_the_view_of_that_page() -> None:
    result, _row = _read_elenco_frame({**_shows("screen 5"), "_fidi_view": "screen 7"}, captured_as=9)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[7], 7)


@pytest.mark.parametrize("reading", [
    {}, _shows(None), _shows("screen 12"), {"_screen": "screen 9"}, {"_screen": {"page": ["screen 9"]}},
    {**_shows("screen 9"), "_status": "ERROR"},
], ids=["without-identity", "page-not-named", "unknown-page", "malformed", "malformed-page", "reader-error"])
def test_a_frame_keeps_its_page_when_the_text_names_none(reading: dict[str, Any]) -> None:
    result, _row = _read_elenco_frame(reading, captured_as=4)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[4], 4)
    assert result["_unresolved_view"] is False


def test_a_frame_whose_text_shows_the_other_side_of_the_practice_is_left_to_review() -> None:
    # Captured as a page of the open practice while its text shows the list of practices: neither name is safe.
    result, _row = _read_elenco_frame(_shows("screen 1", None), captured_as=4)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[4], 4)
    assert result["_unresolved_view"] is True


def test_a_manual_capture_keeps_the_chosen_page() -> None:
    result, _row = _read_elenco_frame(_shows("screen 9"), captured_as=4, view_from_text=False)

    assert (result["_page_type"], result["_page_no"]) == (PAGE_NAMES[4], 4)


def test_a_frame_requires_the_fields_of_the_page_its_text_shows() -> None:
    reading = {**_shows("screen 9"), "fields": {"ndg": _field("123"), "ndg_1": _field("123")}}

    result, _row = _read_elenco_frame(reading, captured_as=4, practice_view="detail")

    assert result["_missing_required_fields"] == ["note_della_richiesta"]


def test_a_reading_keeps_what_its_text_says_the_screen_shows() -> None:
    result, _row = _read_elenco_frame(_shows("screen 9"), captured_as=9)

    assert result["_screen"] == {"application": "bper-pef", "page": "screen 9", "phase": "Istruttoria"}


# Sessions saved while views 7 and 8 were named by the guarantee row open on the same views under their current
# names (src/edge-agent/assets/templates/bper/prompts.json, former_names).
CURRENT_VIEW_NAMES = {7: "Gestione Fidi e Garanzie - Tooltip CONSAP DR BIS", 8: "Gestione Fidi e Garanzie - Tooltip IPOTECA"}
FORMER_VIEW_NAMES = {
    7: "Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 1)",
    8: "Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 2)",
}


def _session_saved_under_former_names(
    directory: Path, pipeline: Any, monkeypatch: pytest.MonkeyPatch, qapp: QCoreApplication,
) -> None:
    """A session written by a version whose catalog named views 7 and 8 by the guarantee row."""
    with monkeypatch.context() as patch:
        patch.setattr(app_paths, "templates_dir", lambda: directory.parent / "former-catalog")
        client = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=directory)
        try:
            client.ingest_frame("job", Image.new("L", (2, 2)), page_no=8, page_type=FORMER_VIEW_NAMES[8])
            _wait_for(lambda: client.frames_in_progress() == 0, qapp)
            client.record_navigation_decision("job", "123", FORMER_VIEW_NAMES[7], "skip", 0)
        finally:
            client.shutdown()


@pytest.mark.parametrize("export_only", [False, True], ids=["capture", "offline-export"])
def test_a_result_saved_under_a_former_view_name_opens_under_its_current_name(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
    export_only: bool,
) -> None:
    directory = tmp_path / "session"
    _session_saved_under_former_names(directory, TextViewPipeline({}), monkeypatch, qapp)

    restored = lec.LocalExtractionClient(
        **({"export_only": True} if export_only else {"pipeline": TextViewPipeline({})}), recovery_dir=directory)
    try:
        assert [r["_page_type"] for r in restored.get_results("job")] == [CURRENT_VIEW_NAMES[8]]
    finally:
        restored.shutdown()


def test_a_navigation_choice_saved_under_a_former_view_name_opens_under_its_current_name(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "session"
    _session_saved_under_former_names(directory, TextViewPipeline({}), monkeypatch, qapp)

    restored = lec.LocalExtractionClient(pipeline=TextViewPipeline({}), recovery_dir=directory)
    try:
        assert [d["page"] for d in restored.navigation_decisions("job")] == [CURRENT_VIEW_NAMES[7]]
    finally:
        restored.shutdown()


def test_a_capture_saved_under_a_former_view_name_is_read_under_its_current_name(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "session"
    _session_saved_under_former_names(directory, BrokenPipeline(), monkeypatch, qapp)

    restored = lec.LocalExtractionClient(pipeline=TextViewPipeline({}), recovery_dir=directory)
    try:
        _wait_for(lambda: restored.frames_in_progress() == 0, qapp)
        assert [r["_page_type"] for r in restored.get_results("job")] == [CURRENT_VIEW_NAMES[8]]
    finally:
        restored.shutdown()


class ReadAsPipeline(TextViewPipeline):
    """A reader that records the view name each frame is read under."""

    def __init__(self) -> None:
        super().__init__({})
        self.read_as: list[str] = []

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict:
        self.read_as.append(screen_id)
        return super().extract_from_image(img, screen_id)


def test_a_capture_saved_under_a_former_view_name_is_read_as_its_current_name(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "session"
    _session_saved_under_former_names(directory, BrokenPipeline(), monkeypatch, qapp)
    reader = ReadAsPipeline()

    restored = lec.LocalExtractionClient(pipeline=reader, recovery_dir=directory)
    try:
        _wait_for(lambda: restored.frames_in_progress() == 0, qapp)
        assert reader.read_as == [CURRENT_VIEW_NAMES[8]]
    finally:
        restored.shutdown()


def test_a_session_saved_under_former_view_names_fills_the_same_steps_of_the_process(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory = tmp_path / "session"
    _session_saved_under_former_names(directory, TextViewPipeline({}), monkeypatch, qapp)
    restored = lec.LocalExtractionClient(pipeline=TextViewPipeline({}), recovery_dir=directory)
    try:
        # After the update the operator captures the same view again.
        restored.ingest_frame("job", Image.new("L", (2, 2)), page_no=8, page_type=CURRENT_VIEW_NAMES[8])
        _wait_for(lambda: len(restored.get_results("job")) == 2, qapp)
        navigation = CaptureNavigation(
            PageRegistry.load(app_paths.templates_dir() / "prompts.json").acquirable("ml"))

        navigation.update(restored.get_results("job"), restored.navigation_decisions("job"))

        state = navigation.snapshot(None, "observed", None)
        assert (state["captured"], state["unavailable"]) == ([CURRENT_VIEW_NAMES[8]], [CURRENT_VIEW_NAMES[7]])
    finally:
        restored.shutdown()


def test_live_capture_skips_recovery_disk_read_when_worker_slot_is_free(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_store import RecoveryStore

    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)
    directory = tmp_path / "session"
    client = lec.LocalExtractionClient(pipeline=FakePipeline(), recovery_dir=directory)
    try:
        client.ingest_frame(
            "job",
            Image.new("RGB", (12, 10), (10, 20, 30)),
            page_no=4,
            page_type="Elenco Soggetti",
            practice_view="selection",
            header_signature="hs1.ram",
        )
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        results = client.get_results("job")
        assert len(results) == 1
        assert results[0]["_status"] == "OK"
        assert results[0]["_header_signature"] == "hs1.ram"
        assert results[0]["_practice_view"] == "selection"
        assert frame_reads == []
        assert client._store.read("frame/job/0").startswith(b"R1\n")
    finally:
        client.shutdown()


def test_queued_captures_beyond_ram_limit_fall_back_to_recovery_disk(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_store import RecoveryStore

    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 1)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)
    pipeline = ControlledPipeline({
        "first": {"ndg": _field("101")},
        "second": {"ndg": _field("202")},
        "third": {"ndg": _field("303")},
    })
    client = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=tmp_path / "session")
    try:
        client.ingest_frame("job", Image.new("RGB", (8, 8), (1, 2, 3)), page_type="first")
        assert pipeline.started["first"].wait(2.0)

        # While the single worker holds "first" in RAM, queued frames fall back to the durable disk copy.
        client.ingest_frame("job", Image.new("RGB", (8, 8), (4, 5, 6)), page_type="second")
        client.ingest_frame("job", Image.new("RGB", (8, 8), (7, 8, 9)), page_type="third")

        pipeline.release["first"].set()
        assert pipeline.started["second"].wait(2.0)
        pipeline.release["second"].set()
        assert pipeline.started["third"].wait(2.0)
        pipeline.release["third"].set()

        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        assert [r["fields"]["ndg"]["value"] for r in client.get_results("job")] == ["101", "202", "303"]
        assert frame_reads == ["frame/job/1", "frame/job/2"]
    finally:
        pipeline.release_all()
        client.shutdown()


def test_live_ram_capture_isolates_pixels_when_caller_mutates_image(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_store import RecoveryStore

    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 1)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)
    started_blocker = threading.Event()
    release_blocker = threading.Event()
    seen_pixels: dict[str, tuple[tuple[int, int], str, bytes]] = {}

    class PixelCapturingPipeline:
        def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
            if screen_id == "blocker":
                started_blocker.set()
                assert release_blocker.wait(timeout=5.0)
            seen_pixels[screen_id] = (img.size, img.mode, img.tobytes())
            return {"screen_id": screen_id, "fields": {"ndg": _field("101")}, "_status": "OK"}

    original = Image.new("RGB", (8, 6), (10, 20, 30))
    original.putpixel((2, 3), (44, 55, 66))
    expected_snapshot = (original.size, original.mode, original.tobytes())

    client = lec.LocalExtractionClient(
        pipeline=PixelCapturingPipeline(), recovery_dir=tmp_path / "session", max_ram_frames=2,
    )
    try:
        client.ingest_frame("job", Image.new("RGB", (4, 4), (1, 1, 1)), page_type="blocker")
        assert started_blocker.wait(2.0)

        client.ingest_frame("job", original, page_type="live")
        # Mutate and close the caller's image while "live" is still waiting in the RAM queue.
        original.paste((250, 1, 2), (0, 0, 8, 6))
        original.close()

        release_blocker.set()
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        assert frame_reads == []
        assert seen_pixels["live"] == expected_snapshot
    finally:
        release_blocker.set()
        client.shutdown()


def test_ram_disk_fallback_and_replay_deliver_identical_pixels_and_metadata(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime, timezone

    from practice_versions import UtcClock
    from recovery_store import RecoveryStore

    # Every path gets the same clock, so the capture origin must match too.
    moment = datetime(2026, 12, 11, 9, 14, tzinfo=timezone.utc)

    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 1)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)

    sample = Image.new("RGB", (16, 12), (240, 245, 250))
    sample.putpixel((3, 4), (12, 34, 56))
    sample.putpixel((11, 9), (98, 76, 54))
    opening_img = Image.new("RGB", (10, 10), (200, 210, 220))

    class RecordingPipeline:
        def __init__(self, *, hold_second: bool = False) -> None:
            self.hold_second = hold_second
            self.second_started = threading.Event()
            self.release_second = threading.Event()
            self.pixels: list[tuple[tuple[int, int], str, bytes]] = []

        def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
            if self.hold_second and screen_id == "Gestione Fidi e Garanzie":
                self.second_started.set()
                self.release_second.wait(timeout=5.0)
            self.pixels.append((img.size, img.mode, img.tobytes()))
            if screen_id == "Elenco Soggetti":
                return {
                    "screen_id": screen_id,
                    "_practice_number": "51350695",
                    "_practice_number_source": "dettaglio",
                    "fields": {"ndg": _field("100"), "ndg_1": _field("100"),
                               "denominazione_1": _field("ROSSI"), "ruolo_1": _field("RICHIEDENTE")},
                    "_status": "OK",
                }
            return {
                "screen_id": screen_id,
                "_practice_number": "51350695",
                "_practice_number_source": "dettaglio",
                "_fidi_view": "screen 5",
                "fields": {"ndg": _field("100"), "n_fido": _field("1"),
                           "descrizione": _field("MUTUO"), "importo_euro": _field("150000")},
                "_status": "OK",
            }

    def run_live(name: str, max_ram_frames: int) -> tuple[tuple[tuple[int, int], str, bytes], dict[str, Any], list[str]]:
        frame_reads.clear()
        monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / f"backup_{name}"))
        reader = RecordingPipeline()
        client = lec.LocalExtractionClient(
            pipeline=reader, recovery_dir=tmp_path / name, max_ram_frames=max_ram_frames,
            clock=UtcClock(lambda: moment),
        )
        try:
            client.ingest_frame(
                "job", opening_img.copy(), page_no=4, page_type="Elenco Soggetti",
                confidence=0.95, practice_view="selection", header_signature="hs1.open",
            )
            _wait_for(lambda: len(client.get_results("job")) == 1, qapp)
            client.ingest_frame(
                "job", sample.copy(), page_no=5, page_type="Gestione Fidi e Garanzie",
                confidence=0.91, practice_view="detail", header_signature="hs1.parity", view_from_text=True,
            )
            _wait_for(lambda: len(client.get_results("job")) == 2, qapp)
            return reader.pixels[1], client.get_results("job")[1], list(frame_reads)
        finally:
            client.shutdown()

    ram_pixels, ram_result, ram_reads = run_live("ram", max_ram_frames=1)
    disk_pixels, disk_result, disk_reads = run_live("disk", max_ram_frames=0)

    # Path 3: post-crash replay of frame/job/1 from durable P1 storage.
    replay_dir = tmp_path / "replay"
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup_replay"))
    blocker = RecordingPipeline(hold_second=True)
    first_owner = lec.LocalExtractionClient(pipeline=blocker, recovery_dir=replay_dir, max_ram_frames=1,
                                            clock=UtcClock(lambda: moment))
    try:
        first_owner.ingest_frame(
            "job", opening_img.copy(), page_no=4, page_type="Elenco Soggetti",
            confidence=0.95, practice_view="selection", header_signature="hs1.open",
        )
        _wait_for(lambda: len(first_owner.get_results("job")) == 1, qapp)
        first_owner.ingest_frame(
            "job", sample.copy(), page_no=5, page_type="Gestione Fidi e Garanzie",
            confidence=0.91, practice_view="detail", header_signature="hs1.parity", view_from_text=True,
        )
        assert blocker.second_started.wait(2.0)
    finally:
        first_owner.shutdown()
        blocker.release_second.set()

    frame_reads.clear()
    replayer = RecordingPipeline()
    resumed = lec.LocalExtractionClient(pipeline=replayer, recovery_dir=replay_dir, max_ram_frames=1,
                                        clock=UtcClock(lambda: moment))
    try:
        _wait_for(lambda: len(resumed.get_results("job")) == 2, qapp)
        replay_pixels = replayer.pixels[0]
        replay_result = resumed.get_results("job")[1]
        replay_reads = list(frame_reads)
    finally:
        resumed.shutdown()

    assert ram_reads == []
    assert "frame/job/1" in disk_reads
    assert "frame/job/1" in replay_reads
    assert ram_pixels == disk_pixels == replay_pixels
    assert ram_result == disk_result == replay_result


def test_ingest_frame_rejects_non_bool_view_from_text(
    tmp_path: Path, isolated_edge_backup: Path,
) -> None:
    client = lec.LocalExtractionClient(pipeline=FakePipeline(), recovery_dir=tmp_path / "session")
    try:
        with pytest.raises(ValueError, match="Origine della vista"):
            client.ingest_frame("job", Image.new("RGB", (4, 4)), view_from_text=1)  # type: ignore[arg-type]
    finally:
        client.shutdown()


def test_memory_error_on_ram_copy_falls_back_to_recovery_disk(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_store import RecoveryStore

    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    real_copy = Image.Image.copy
    failed_once = {"done": False}

    def oom_once(self: Image.Image) -> Image.Image:
        if not failed_once["done"] and self.size == (12, 10):
            failed_once["done"] = True
            raise MemoryError("low ram")
        return real_copy(self)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)
    monkeypatch.setattr(Image.Image, "copy", oom_once)
    client = lec.LocalExtractionClient(pipeline=FakePipeline(), recovery_dir=tmp_path / "session")
    try:
        seq = client.ingest_frame("job", Image.new("RGB", (12, 10), (15, 25, 35)), page_type="Elenco Soggetti")
        assert seq == 0
        _wait_for(lambda: client.frames_in_progress() == 0, qapp)
        results = client.get_results("job")
        assert len(results) == 1
        assert results[0]["_status"] == "OK"
        assert frame_reads == ["frame/job/0"]
    finally:
        client.shutdown()


def test_ram_slot_is_released_after_extraction_error(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recovery_store import RecoveryStore

    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 1)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    frame_reads: list[str] = []
    real_read = RecoveryStore.read

    def spy_read(self: RecoveryStore, key: str) -> bytes:
        if key.startswith("frame/"):
            frame_reads.append(key)
        return real_read(self, key)

    monkeypatch.setattr(RecoveryStore, "read", spy_read)

    class FailFirstPipeline:
        def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
            if screen_id == "bad":
                raise RuntimeError("transient read error")
            return {"screen_id": screen_id, "fields": {"ndg": _field("202")}, "_status": "OK"}

    client = lec.LocalExtractionClient(pipeline=FailFirstPipeline(), recovery_dir=tmp_path / "session", max_ram_frames=1)
    try:
        client.ingest_frame("job", Image.new("RGB", (8, 8), (1, 2, 3)), page_type="bad")
        _wait_for(lambda: len(client.get_results("job")) == 1, qapp)
        assert client.get_results("job")[0]["_status"] == "ERROR"

        client.ingest_frame("job", Image.new("RGB", (8, 8), (4, 5, 6)), page_type="good")
        _wait_for(lambda: len(client.get_results("job")) == 2, qapp)
        assert client.get_results("job")[1]["_status"] == "OK"
        assert frame_reads == []
    finally:
        client.shutdown()


def test_shutdown_closes_queued_ram_frames_and_preserves_disk_replay(
    tmp_path: Path, isolated_edge_backup: Path, qapp: QCoreApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lec, "PARALLEL_WORKERS", 1)
    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "1")
    closed_copies: list[tuple[int, int]] = []
    real_copy = Image.Image.copy

    def tracking_copy(self: Image.Image) -> Image.Image:
        copied = real_copy(self)
        if copied.size == (14, 10):
            real_close = copied.close

            def tracked_close() -> None:
                closed_copies.append(copied.size)
                real_close()

            copied.close = tracked_close  # type: ignore[method-assign]
        return copied

    monkeypatch.setattr(Image.Image, "copy", tracking_copy)
    pipeline = ControlledPipeline({
        "blocker": {"ndg": _field("101")},
        "queued_ram": {"ndg": _field("202")},
    })
    directory = tmp_path / "session"
    client = lec.LocalExtractionClient(pipeline=pipeline, recovery_dir=directory, max_ram_frames=2)
    try:
        client.ingest_frame("job", Image.new("RGB", (8, 8), (1, 2, 3)), page_type="blocker")
        assert pipeline.started["blocker"].wait(2.0)
        client.ingest_frame("job", Image.new("RGB", (14, 10), (4, 5, 6)), page_type="queued_ram")
    finally:
        client.shutdown()
        pipeline.release_all()

    assert closed_copies == [(14, 10)]

    replay_pipeline = ControlledPipeline({
        "blocker": {"ndg": _field("101")},
        "queued_ram": {"ndg": _field("202")},
    })
    replay_pipeline.release_all()
    resumed = lec.LocalExtractionClient(pipeline=replay_pipeline, recovery_dir=directory)
    try:
        _wait_for(lambda: len(resumed.get_results("job")) == 2, qapp)
        assert [r["fields"]["ndg"]["value"] for r in resumed.get_results("job")] == ["101", "202"]
    finally:
        resumed.shutdown()



