"""LocalExtractionClient — bridges BPERCaptureWorker to the offline OCRia-nano + LiLT reader."""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import threading
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple
from PIL import Image
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from PyQt6 import QtCore

# Add project root to sys.path so extraction/training packages are importable
# (solo da sorgente: nel bundle il package è già nell'archivio PyInstaller)
import app_paths

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

try:
    from dotenv import load_dotenv
    load_dotenv(app_paths.env_file())
except Exception:
    pass

from extraction.fields import FIELD_KEYS
from extraction.normalization import is_nullish, safe_field

from capture_navigation import CaptureNavigation, PracticeCoverage
from excel_export import ExportNotice, VersionStamp, build_columns, write_workbook
from extraction.field_definitions import CANONICAL_FIELD_DEFINITIONS
from operator_identity import Operator
import practice_ledger as ledger_kinds
from practice_ledger import LedgerEntry, PracticeLedger, is_practice_number, utc_now
from recovery_history import RESTORE_MARKER
from practice_export import PracticeStatus, SessionPart, changed_fields, exported_values, merge_sessions
from extraction_pool import DaemonThreadPool
from extraction_service import ExtractionService, ImageReader, worker_limit
from page_registry import PageRegistry
from practice_consolidation import CORRECTABLE_KEYS, PracticeEngine, PracticeRecord, correction_key, has_content
from screen_workflow import load_installed_workflow, missing_required_fields
from session_frames import CaptureStamp, encode_pixels, json_bytes, pack_pending, pending_metadata, unpack_pending
from text_views import FIDI_SCREENS
from work_queue import REVIEW_STATES, QueueSnapshot, WorkQueue

PARALLEL_WORKERS = int(os.getenv("PARALLEL_WORKERS", "4"))

# Excel refuses cells longer than this, so a pasted text is cut here.
MAX_CORRECTION_LENGTH = 32767


def _checked_result(result: dict) -> dict:
    """Reject unusable field payloads before they can enter the ordered merge."""
    fields = result.get("fields") or {}
    try:
        if not isinstance(fields, dict):
            raise ValueError("Formato dei campi non valido.")
        for key in fields.keys() & FIELD_KEYS:
            if not math.isfinite(safe_field(fields, key)["confidence"]):
                raise ValueError("Confidenza del campo non valida.")
    except (TypeError, ValueError, OverflowError) as exc:
        return {**result, "fields": {}, "_status": "ERROR", "_error": str(exc)}
    return result


# ============================================================
# Diagnostics
# ============================================================


def _log_extraction(job_id: str, result: Dict[str, Any]) -> None:
    """Print the per-frame diagnostics to stdout.

    In the windowed bundle stdout is edge-agent.log (edge_agent.py:15-25). This
    is the only place confidence, cost and field provenance survive now that the
    diagnostic tab is gone: the UI shows business data only.
    """
    meta = result.get("_meta_agg") or {}
    sources = result.get("_field_sources") or {}

    print(
        f"[EXTRACT] job={job_id} screen={result.get('screen_id')!r} "
        f"page={result.get('_page_type')!r} status={result.get('_status')} "
        f"calls={meta.get('calls', 0)} tokens={meta.get('total_tokens', 0)} "
        f"cost=${float(meta.get('estimated_cost_usd', 0.0) or 0.0):.6f} "
        f"latency={meta.get('latency_ms', 0)}ms"
    )

    error = result.get("_error")
    if error:
        print("[EXTRACT]   extraction failed")

    for key, payload in (result.get("fields") or {}).items():
        if not isinstance(payload, dict):
            continue
        value = payload.get("value")
        if value is None or str(value).strip() == "":
            continue
        confidence = payload.get("confidence") or 0.0
        print(
            f"[EXTRACT]   {key} present conf={float(confidence):.2f} "
            f"src={sources.get(key, '?')}"
        )


# ============================================================
# Operator corrections
# ============================================================


def clean_correction(value: Optional[str]) -> Optional[str]:
    """Text the operator typed, made safe for the workbook; empty means cleared."""
    if value is None:
        return None
    text = ILLEGAL_CHARACTERS_RE.sub("", str(value)).strip()[:MAX_CORRECTION_LENGTH]
    return text or None


def _fingerprint(records: Sequence[PracticeRecord], labels: Dict[str, str]) -> Optional[str]:
    """Hash of the exportable content, or None when there is nothing to export.

    An error-only session consolidates to one empty record: it has no content, so
    closing the app must not ask the operator to export it.
    """
    rows = [
        (record.edit_key, [(key, record.fields[key]["value"]) for key in FIELD_KEYS])
        for record in records
    ]
    if not any(has_content(record) for record in records):
        return None
    return hashlib.sha256(json_bytes([rows, sorted(labels.items())])).hexdigest()


class ExportStatus(NamedTuple):
    practices: int
    pending: int
    outdated: bool
    unresolved: int = 0

    @property
    def incomplete(self) -> bool:
        return bool(self.pending or self.unresolved)


class ExportReceipt(NamedTuple):
    written: int
    pending: int
    unresolved: int
    # Numbered practices of the workbook still missing mandatory views (ADR 0052 lets the operator proceed).
    missing_views: tuple[PracticeCoverage, ...] = ()

    @property
    def partial(self) -> bool:
        return bool(self.pending or self.unresolved)


class ExportPendingError(RuntimeError):
    """The operator has not approved an export with missing readings."""


class PracticeIncompleteError(RuntimeError):
    """A complete export of the practice was asked while something is still missing (ADR 0057)."""

    def __init__(self, status: PracticeStatus) -> None:
        super().__init__("La pratica non è completa:\n" + "\n".join(status.blockers))
        self.status = status


class LedgerUnavailableError(OSError):
    """The archive did not record the export: nothing was written (ADR 0057)."""


class PracticeExportReceipt(NamedTuple):
    path: str
    practice: str
    version: Optional[int]   # None: export not registered
    export_id: str
    kind: str
    confirmed: bool          # False: the file exists but its confirmation is missing (esito ignoto)
    changed: tuple[str, ...]  # field keys changed since the previous written version
    contradictions: int

    @property
    def registered(self) -> bool:
        return self.version is not None


UNREGISTERED_DIRECTORY = "export-non-registrati"


_PARTIAL_EXPORT_PREFIX = "partial:"


def _page_catalog() -> PageRegistry | None:
    """The catalog that names a view read from the text; without it a frame keeps the view it was captured as."""
    try:
        return PageRegistry.load(app_paths.templates_dir() / "prompts.json")
    except (OSError, ValueError, TypeError, AttributeError):
        return None


class _ReadingView(NamedTuple):
    practice: str | None
    context: int | None
    page_no: int
    page: str
    process: str | None
    revision: int | None
    digest: str | None
    provisional: bool

    def replaces(self, previous: _ReadingView) -> bool:
        if self.provisional or (self.process, self.revision) != (previous.process, previous.revision):
            return False
        same_practice = previous.practice == self.practice
        if previous.provisional:
            same_opening = previous.practice is None and self.context is not None and self.context == previous.context
            return bool((same_practice or same_opening) and self.digest and self.digest == previous.digest)
        return same_practice and (self.page_no, self.page) == (previous.page_no, previous.page)


def _reading_view(result: dict[str, Any], practice: str | None) -> _ReadingView | None:
    page_no = result.get("_page_no", 0)
    page_name = result.get("_page_type") or ""
    if (page_no or page_name) and result.get("_practice_view") in {"list", "selection", "detail"}:
        return _ReadingView(practice, result.get("_capture_context"), page_no, page_name,
                            result.get("_process_id"), result.get("_process_revision"), result.get("_capture_digest"),
                            bool(result.get("_unresolved_view")))
    return None


class LocalExtractionClient(QtCore.QObject):
    """
    Local extraction client implementing the ingest_frame() interface
    expected by BPERCaptureWorker.

    Runs extraction on the local pool and emits result_ready when done.
    The desktop provides a recovery directory for all accepted work.
    Compatible surface: start_job(), ingest_frame(), requeue_job(),
    get_results(), frame_queued (signal), shutdown(), pending_extractions().
    """

    tracks_practice_selection = True
    result_ready = QtCore.pyqtSignal(str, dict)   # (job_id, result)
    practices_updated = QtCore.pyqtSignal(str)    # consolidated snapshot available
    frame_finished = QtCore.pyqtSignal(str, str, str)  # session, page, status
    frame_queued = QtCore.pyqtSignal(str, str)    # (job_id, page_type)
    recovery_error = QtCore.pyqtSignal(str)
    history_warning = QtCore.pyqtSignal(str)

    def __init__(
        self,
        parent: Optional[QtCore.QObject] = None,
        pipeline: Optional[ImageReader] = None,
        *,
        recovery_dir: Optional[Path] = None,
        export_only: bool = False,
        operator: Optional[Operator] = None,
        require_operator: bool = False,
    ) -> None:
        super().__init__(parent)
        self._export_only = export_only
        # The declared operator signs acquisitions, corrections, decisions and exports (ADR 0057).
        self._operator = operator
        self._require_operator = require_operator
        self._recovering = False
        self._recovery_dir = recovery_dir
        self._ledger = PracticeLedger(self._ledger_insert)
        if export_only and recovery_dir is None:
            raise ValueError("L'esportazione di recupero richiede un archivio esistente.")

        if not export_only:
            print(f"[OFFLINE] motore locale attivo (modelli: {app_paths.models_dir()})")

        self._service = None
        self._pool = None
        self._queue = WorkQueue()
        self._worker_limit = 0
        if not export_only:
            # The shipped reader serializes OCR and LiLT. Dispatch only one job
            # to it so the remaining captures wait before their timeout starts.
            limit = 1 if pipeline is None else worker_limit(PARALLEL_WORKERS)
            self._worker_limit = limit
            if pipeline is None:
                self._service = ExtractionService(limit)
                pipeline = self._service
            self._pool = DaemonThreadPool(max_workers=limit)
        self._pipeline = pipeline
        # The catalog names Gestione Fidi views read from the text and brings saved page names up to date.
        self._pages = _page_catalog()
        self.workflow = load_installed_workflow()

        self._results: Dict[str, List[Dict[str, Any]]] = {}
        self._engines: dict[str, PracticeEngine] = defaultdict(PracticeEngine)
        self._records: dict[str, tuple[PracticeRecord, ...]] = {}
        self._completed: Dict[str, Dict[int, Dict[str, Any]]] = {}
        # Track the published slots that still block the ordinary export.
        self._unresolved: dict[str, dict[int, _ReadingView | None]] = defaultdict(dict)
        self._next_capture_sequence: Dict[str, int] = {}
        self._job_processes: dict[str, str] = {}
        # Last accepted visit, never the practice displayed by the GUI.
        self._capture_contexts: dict[str, tuple[int | None, str]] = {}
        self._lock = threading.Lock()

        # In-memory views of the committed session data.
        # {job: {normalized NDG: {schema_key: value}}}, renamed column labels shared by
        # every export, the start (ordinal, time) of each session and the fingerprint
        # of what each session last exported.
        self._corrections: Dict[str, Dict[str, Dict[str, Optional[str]]]] = {}
        self._column_labels: Dict[str, str] = {}
        self._started: Dict[str, Tuple[int, datetime]] = {}
        self._exported: Dict[str, Optional[str]] = {}
        self._drafts: dict[str, dict[str, str]] = {}
        self._navigation: dict[str, list[dict]] = {}
        self._review_exclusions: dict[str, dict[int, str]] = defaultdict(dict)
        self._writer = threading.RLock()
        self._closed = False
        self._store = None
        self._history = None
        self.has_recovery = recovery_dir is not None
        self.recovered_jobs: tuple[str, ...] = ()
        self.recovered_from_backup = False
        self.recovery_problem = ""
        self.history_problem = ""
        if recovery_dir is not None:
            from recovery_history import RecoveryHistory
            from recovery_store import RecoveryStore
            try:
                self._store = RecoveryStore(recovery_dir, backup_directory=app_paths.backup_dir(),
                                            create=not export_only)
                self.recovered_from_backup = self._store.recovered_from_backup
                if not export_only:
                    self._history = RecoveryHistory(
                        self._store.primary_path, self._store.replica_directory,
                        on_error=self._report_history_warning,
                    )
                self._recovering = True
                try:
                    self._recover_sessions()
                finally:
                    self._recovering = False
                self._reconcile_markers()
            except Exception as exc:
                self.shutdown()
                raise OSError(f"Archivio delle sessioni non disponibile. {exc}") from exc

    def _recover_sessions(self) -> None:
        """Load ordered results and defer pending image decoding to the pool."""
        pending = []
        slots: dict[str, set[int]] = defaultdict(set)
        recovered: dict[str, dict[int, dict]] = defaultdict(dict)
        captures: dict[tuple[str, int], tuple[str, str, int | None, str | None]] = {}
        for key in self._store.keys():
            data = self._store.read(key)
            if key == "labels":
                self._column_labels = json.loads(data)
                continue
            kind, job, *tail = key.split("/")
            if kind == ledger_kinds.PREFIX:
                self._ledger.load(key, data)
            elif kind == "session":
                ordinal, timestamp = json.loads(data)
                self._started[job] = ordinal, datetime.fromisoformat(timestamp)
            elif kind == "edits":
                edits = json.loads(data)
                self._corrections[job] = edits["corrections"]
                if edits.get("draft") is not None:
                    self._drafts[job] = edits["draft"]
            elif kind == "export":
                self._exported[job] = json.loads(data)
            elif kind == "navigation":
                self._navigation[job] = [
                    {**decision, "page": self._current_page_name(decision.get("page"))}
                    if isinstance(decision, dict) else decision
                    for decision in json.loads(data)
                ]
            elif kind == "review_exclusion":
                reason = json.loads(data)["reason"]
                if not isinstance(reason, str) or not reason.strip():
                    raise ValueError("Motivo dell'esclusione non valido.")
                self._review_exclusions[job][int(tail[0])] = reason
            elif kind == "frame":
                sequence = int(tail[0])
                slots[job].add(sequence)
                if data.startswith(b"P1\n"):
                    pending.append((job, sequence))
                    number, page, _, view, context, practice, _, _, stamp = pending_metadata(data)
                    process = stamp.process_id if stamp is not None else None
                    page = self._current_page_name(page) or f"pagina {number}"
                elif data.startswith(b"R1\n"):
                    result = json.loads(data[3:])
                    if result["_capture_sequence"] != sequence:
                        raise ValueError("Progressivo del risultato incoerente.")
                    result = _checked_result(result)
                    if result.get("_page_type"):
                        result["_page_type"] = self._current_page_name(result["_page_type"])
                    recovered[job][sequence] = result
                    page = result.get("_page_type") or result.get("screen_id") or "Schermata"
                    view = result.get("_practice_view", "")
                    context, practice = result.get("_capture_context"), result.get("_capture_practice")
                    process = result.get("_process_id")
                else:
                    raise ValueError("Formato del fotogramma non riconosciuto.")
                if process and self._job_processes.setdefault(job, process) != process:
                    raise ValueError("Processi diversi nella stessa sessione di cattura.")
                captures[job, sequence] = page, view, context, practice
            else:
                raise ValueError("Versione dell'archivio delle sessioni non riconosciuta.")
        self._ledger.finish_loading()
        for job, exclusions in self._review_exclusions.items():
            for sequence in exclusions:
                if sequence not in recovered[job]:
                    raise ValueError("Esclusione senza una lettura archiviata.")
                recovered[job][sequence]["_operator_excluded"] = True
        for job in sorted(slots, key=lambda item: self._started.get(item, (0,))[0]):
            sequences = slots[job]
            if job not in self._started or sequences != set(range(len(sequences))):
                raise ValueError("Sequenza di catture incompleta.")
            self._next_capture_sequence[job] = len(sequences)
            label = self.session_label(job)
            for sequence in range(len(sequences)):
                page, view, context, practice = captures[job, sequence]
                self._queue.accept(job, sequence, label, page, context, practice)
                self._capture_contexts[job] = context, view
            self._publish_completed(job, recovered[job])
        self.recovered_jobs = tuple(job for job in sorted(slots, key=self._started.__getitem__))
        if self._pool is not None:
            for job, sequence in sorted(pending, key=lambda pair: (self._started[pair[0]][0], pair[1])):
                self._pool.submit(self._resume_frame, job, sequence)

    def pending_capture_sequences(self, job: str) -> tuple[int, ...]:
        """Slots without a result, excluding completed results held behind a gap."""
        with self._lock:
            prefix = len(self._results.get(job, []))
            completed = self._completed.get(job, {})
            return tuple(slot for slot in range(prefix, self._next_capture_sequence.get(job, 0))
                         if slot not in completed)

    def _resume_frame(self, job: str, sequence: int) -> None:
        self._queue_state(job, sequence, "preparing")
        try:
            with self._writer:
                if self._closed:
                    return
                data = self._store.read(f"frame/{job}/{sequence}")
            image, page_no, page, confidence, view, context, practice, header, from_text, stamp = unpack_pending(data)
        except Exception as exc:
            self._queue_state(job, sequence, "storage_error")
            self._report_recovery_failure(exc)
            return
        self._process_frame(job, image, page_no, page, confidence, "{}", sequence, view, context, practice, header,
                            from_text, stamp)

    def _report_recovery_failure(self, exc: Exception) -> None:
        with self._writer:
            if self.recovery_problem:
                return
            self.recovery_problem = f"Archivio di recupero non disponibile. Verifica spazio e accesso, poi riapri l’agent. {type(exc).__name__}"
        self.recovery_error.emit(self.recovery_problem)

    def _report_history_warning(self, message: str) -> None:
        with self._writer:
            if self._closed:
                return
            self.history_problem = message
        self.history_warning.emit(message)

    def _write(self, key: str, data: bytes) -> None:
        if self._export_only:
            raise RuntimeError("L'archivio è aperto per la sola esportazione.")
        if self._closed:
            raise RuntimeError("Extraction pool has stopped accepting frames")
        if self._store is None:
            return
        if self.recovery_problem:
            raise OSError(self.recovery_problem)
        try:
            self._store.put(key, data)
        except Exception as exc:
            self._report_recovery_failure(exc)
            raise OSError(self.recovery_problem) from exc
        # Avoid taking a first historical snapshot of an empty, newly registered job.
        if self._history is not None and not key.startswith("session/"):
            self._history.request()

    # ------------------------------------------------------------------ Operator and practice ledger

    @property
    def operator(self) -> Optional[Operator]:
        return self._operator

    def set_operator(self, operator: Optional[Operator]) -> None:
        """The operator of the next acquisitions, corrections, decisions and exports."""
        self._operator = operator
        if operator is not None:
            print(f"[OPERATORE] {operator.name} ({operator.windows_user})")

    def _ledger_writable(self) -> bool:
        return not self._export_only or self._operator is not None

    def _ledger_insert(self, key: str, data: bytes) -> None:
        """Insert one ledger record; the store refuses an existing key (append-only)."""
        if not self._ledger_writable():
            raise RuntimeError("L'archivio è aperto per la sola esportazione.")
        if self._closed:
            raise RuntimeError("Extraction pool has stopped accepting frames")
        if self._store is None:
            return
        if self.recovery_problem:
            raise LedgerUnavailableError(self.recovery_problem)
        try:
            self._store.insert(key, data)
        except Exception as exc:
            self._report_recovery_failure(exc)
            raise LedgerUnavailableError(self.recovery_problem) from exc
        if self._history is not None:
            self._history.request()

    def _record_acquisitions(self, job: str, assigned: dict[int, str]) -> None:
        """Number each reading attributed to a practice once (gN, ADR 0056)."""
        if not assigned or not self._ledger_writable():
            return
        with self._lock:
            published = self._results.get(job, [])
            pages = {seq: str(published[seq].get("_page_type") or "") if seq < len(published) else ""
                     for seq in assigned}
            label = self._label_locked(job)
        for sequence, practice in sorted(assigned.items()):
            if not is_practice_number(practice):
                continue
            try:
                g = self._ledger.record_acquisition(practice, job, label, sequence, pages[sequence], self._operator,
                                                    reconciled=self._recovering)
            except Exception as exc:  # noqa: BLE001 - numbered again at the next start
                print(f"[REGISTRO] acquisizione non registrata pratica={practice} ({type(exc).__name__})")
                return
            if g is not None:
                print(f"[REGISTRO] pratica={practice} acquisizione=g{g} sessione={label} progressivo={sequence + 1}")

    def _reconcile_markers(self) -> None:
        """Record what happened while the archive could not: a restore and unregistered exports."""
        if self._store is None or not self._ledger_writable() or self._recovery_dir is None:
            return
        marker = Path(self._recovery_dir) / RESTORE_MARKER
        if marker.is_file():
            try:
                restored = json.loads(marker.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                restored = {}
            with self._lock:
                numbers = {record.practice_number for records in self._records.values() for record in records
                           if record.practice_number}
            for practice in sorted(numbers | set(self._ledger.practices())):
                self._ledger.append(practice, ledger_kinds.RESTORE, self._operator, {
                    "snapshot": str(restored.get("snapshot") or ""), "restored_at": str(restored.get("at") or ""),
                })
            marker.unlink(missing_ok=True)
        pending = Path(self._store.replica_directory) / UNREGISTERED_DIRECTORY
        for path in sorted(pending.glob("*.json")) if pending.is_dir() else ():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                practice = str(data["practice"])
            except (OSError, ValueError, KeyError):
                continue
            if is_practice_number(practice):
                self._ledger.append(practice, ledger_kinds.EXPORT_UNREGISTERED, self._operator, data)
                print(f"[REGISTRO] pratica={practice} export non registrato riconciliato id={data.get('export_id')}")
            path.unlink(missing_ok=True)

    # ------------------------------------------------------------------ APIClient-compatible interface

    def _register_job_locked(self, job_id: str) -> None:
        if job_id not in self._started:
            ordinal, timestamp = len(self._started) + 1, datetime.now()
            self._write(f"session/{job_id}", json_bytes([ordinal, timestamp.isoformat()]))
            with self._lock:
                self._started[job_id] = ordinal, timestamp

    def start_job(self) -> str:
        """Generate a new local job ID.

        The session number is assigned with its first frame, so a start/stop with no
        frame in between does not leave a gap in "Sessione 1, 2, ...".
        """
        return str(uuid.uuid4())

    def ingest_frame(
        self,
        job_id: str,
        img: Image.Image,
        page_no: int = 0,
        page_type: str = "",
        confidence: float = 0.0,
        fields_json: str = "{}",
        practice_view: str = "",
        header_signature: str | None = None,
        view_from_text: bool = False,
    ) -> int:
        """Enqueue a frame and return its zero-based capture sequence for the job.

        Called from the capture QThread; extraction runs on the internal
        daemon pool so the capture loop never waits for extraction. A stopped
        pool raises RuntimeError without emitting frame_queued.
        `header_signature` is the serialized identity strip of the frame as
        captured (header_signature.py); it is published with the result.
        `view_from_text` marks a frame captured as Gestione Fidi: its view is the one its text shows (ADR 0050).
        """
        # Reserve only accepted slots. A fast completion waits for this lock,
        # so it cannot publish before the sequence has been committed.
        if self.has_recovery and (not job_id or "/" in job_id):
            raise ValueError("Identificativo di sessione non valido.")
        if practice_view not in ("", "list", "detail", "selection", "unknown"):
            raise ValueError("Contesto di navigazione non valido.")
        if header_signature is not None and not isinstance(header_signature, str):
            raise ValueError("Impronta della testata non valida.")
        if self._require_operator and self._operator is None:
            raise RuntimeError("Indica l'operatore prima di acquisire.")
        pixels = encode_pixels(img) if self.has_recovery else None
        stamp = self._capture_stamp(img, page_type, view_from_text) if practice_view and self.workflow.id else None
        with self._writer:
            if self._closed or self._pool is None:
                raise RuntimeError("Extraction pool has stopped accepting frames")
            process = self._job_processes.get(job_id)
            if process and (stamp is None or stamp.process_id != process):
                raise ValueError("La sessione appartiene a un altro processo. Avvia una nuova sessione di cattura.")
            self._register_job_locked(job_id)
            label = self.session_label(job_id)
            sequence = self._next_capture_sequence.get(job_id, 0)
            context, prior_view = self._capture_contexts.get(job_id, (None, ""))
            engine = self._engines[job_id]
            if not practice_view:
                context = None
            elif (practice_view != "detail" or prior_view not in {"selection", "detail"}
                  or context is None or engine.context_closed(context)):
                context = sequence
            practice = (engine.confirmed_practice(context, self._completed.get(job_id, {}).get(context))
                        if context is not None else None)
            if pixels is not None:
                payload = pack_pending(pixels, page_no, page_type, confidence, practice_view, context, practice,
                                       header_signature, view_from_text, stamp)
                self._write(f"frame/{job_id}/{sequence}", payload)
            with self._lock:
                if self.has_recovery:
                    accepted = self._pool.submit(self._resume_frame, job_id, sequence)
                else:
                    accepted = self._pool.submit(
                        self._process_frame, job_id, img, page_no, page_type,
                        confidence, fields_json, sequence, practice_view, context, practice,
                        header_signature, view_from_text, stamp,
                    )
                if not accepted:
                    raise RuntimeError("Extraction pool has stopped accepting frames")
                self._queue.accept(job_id, sequence, label, page_type or f"pagina {page_no}", context, practice)
                self._capture_contexts[job_id] = context, practice_view
                self._next_capture_sequence[job_id] = sequence + 1
                if stamp is not None:
                    self._job_processes[job_id] = stamp.process_id

        self.frame_queued.emit(job_id, page_type)
        return sequence

    def _capture_stamp(self, img: Image.Image, name: str, view_from_text: bool) -> CaptureStamp:
        page = self._pages.resolve(name) if self._pages is not None else None
        digest = None
        if page is not None and page.template in FIDI_SCREENS.values():
            pixels = hashlib.blake2b(f"{img.mode}:{img.size}".encode(), digest_size=16)
            pixels.update(img.tobytes())
            digest = pixels.hexdigest()
        templates = tuple(FIDI_SCREENS.values()) if view_from_text else (page.template,) if page is not None else ()
        requirements = tuple((key, step.required_fields) for key in templates
                             if (step := self.workflow.step_for(key)) is not None)
        return CaptureStamp(self.workflow.id, self.workflow.revision, digest, requirements)

    def _process_frame(
        self,
        job_id: str,
        img: Image.Image,
        page_no: int,
        page_type: str,
        confidence: float,
        fields_json: str,
        capture_sequence: int,
        practice_view: str = "",
        context: int | None = None,
        practice: str | None = None,
        header_signature: str | None = None,
        view_from_text: bool = False,
        stamp: CaptureStamp | None = None,
    ) -> None:
        """Pool worker: run the pipeline and publish the result."""
        page_type = self._current_page_name(page_type)  # a capture saved before a rename
        screen_id = page_type if page_type else f"pagina {page_no}"

        self._queue_state(job_id, capture_sequence, "reading")
        try:
            # extract_from_image (not extract_from_screen): the Edge Agent has
            # already pre-processed the image, normalize_image would be redundant.
            if self._service is None:
                response = self._pipeline.extract_from_image(img, screen_id)
            else:
                response = self._service.read(img, screen_id, on_retry=lambda: self._queue_state(
                    job_id, capture_sequence, "retrying"))
            result = _checked_result(response)
        except Exception as e:  # noqa: BLE001
            result = {
                "screen_id": screen_id,
                "fields": {},
                "_status": "ERROR",
                "_error": str(e),
            }
            if isinstance(e, TimeoutError):
                result["_timed_out"] = True

        if practice_view:
            if context is not None:
                result["_capture_context"] = context
                result["_capture_practice"] = practice
            source = result.get("_practice_number_source")
            expected = "elenco" if practice_view == "list" else "dettaglio"
            if result.get("_practice_number") and source != expected:
                # The router and the identity reader must agree that a file was opened.
                result["_practice_number"] = None
                result["_practice_context_conflict"] = True
            result["_practice_view"] = practice_view
        if header_signature is not None:
            result["_header_signature"] = header_signature
        if view_from_text:
            page_no, page_type = self._view_from_text(result, page_no, page_type)
            result["_unresolved_view"] = result.get("_fidi_view") not in FIDI_SCREENS.values()
        result["_page_type"] = page_type
        result["_page_no"] = page_no
        result["_page_confidence"] = confidence
        result["_capture_sequence"] = capture_sequence
        if stamp is not None:
            result.update(_process_id=stamp.process_id, _process_revision=stamp.process_revision,
                          _capture_digest=stamp.image_digest)
            if stamp.view_requirements and result.get("_status") not in {"ERROR", "NOT_BPER"}:
                required = next((fields for key, fields in stamp.view_requirements
                                 if not view_from_text or key == result.get("_fidi_view")), ())
                result["_missing_required_fields"] = missing_required_fields(result, required)

        try:
            _log_extraction(job_id, result)
        except Exception as exc:  # noqa: BLE001
            # Diagnostics must not leave a missing slot that blocks later results.
            result["_diagnostic_error"] = str(exc)

        payload = None
        if self.has_recovery and result.get("_status") != "ERROR":
            self._queue_state(job_id, capture_sequence, "saving")
            try:
                payload = b"R1\n" + json_bytes(result)
            except (TypeError, ValueError, OverflowError) as exc:
                result.update(fields={}, _status="ERROR", _error=str(exc))
        with self._writer:
            if self._closed and self.has_recovery:
                return  # Pending slots are replayed by the next owner.
            if payload is not None:
                try:
                    self._write(f"frame/{job_id}/{capture_sequence}", payload)
                except Exception as exc:
                    self._queue_state(job_id, capture_sequence, "storage_error")
                    self._report_recovery_failure(exc)
                    return
            # When the provider failed, keep the original pixels on disk for retry on restart.
            merged = self._publish_completed(job_id, {capture_sequence: result})

        if merged:
            self.practices_updated.emit(job_id)
        self.frame_finished.emit(job_id, page_type or screen_id, str(result.get("_status") or "OK"))
        self.result_ready.emit(job_id, dict(result))

    def _current_page_name(self, name: Any) -> Any:
        """A page name saved before the catalog renamed its page, brought to the current name (prompts.json)."""
        return self._pages.current_name(name) if self._pages is not None and isinstance(name, str) else name

    def _view_from_text(self, result: dict[str, Any], page_no: int, page_type: str) -> tuple[int, str]:
        """The Gestione Fidi view the reader read from the text; a failed or unnamed read keeps the captured view."""
        if result.get("_status") == "ERROR":
            return page_no, page_type
        label = result.get("_fidi_view")
        page = self._pages.resolve(label) if self._pages is not None and label in FIDI_SCREENS.values() else None
        return (page.order, page.name) if page is not None else (page_no, page_type)

    def _publish_completed(self, job: str, incoming: dict[int, dict]) -> bool:
        """The single writer merges off the UI lock and publishes the prefix atomically."""
        engine = self._engines[job]
        with self._lock:
            completed = self._completed.setdefault(job, {})
            completed.update(incoming)
            published = self._results.setdefault(job, [])
            start = len(published)
            for sequence, result in incoming.items():
                state = "failed_waiting" if result.get("_status") == "ERROR" else "waiting"
                practice = (engine.confirmed_practice(sequence, result)
                            if result.get("_capture_context") == sequence else None)
                self._queue.update(job, sequence, state, practice, page=result.get("_page_type"))
        end = start
        while end in completed:
            end += 1
        if end == start:
            return False
        frames = [completed[i] for i in range(start, end)]
        excluded: set[int] = set()
        assigned = engine.merge(frames, self._corrections.get(job, {}), excluded=excluded)
        records = engine.records(exportable_only=True)
        awaiting = engine.awaiting_association()
        with self._lock:
            unresolved = self._unresolved[job]
            review_exclusions = self._review_exclusions.get(job, {})
            for seq, practice in assigned.items():
                if seq < start:
                    result = published[seq]
                    state = self._assigned_state(result)
                    self._queue.mark_assigned(job, seq, state, practice)
                    if state == "incomplete":
                        unresolved[seq] = _reading_view(result, practice)
                    else:
                        unresolved.pop(seq, None)
                        self._resolve_replaced_readings_locked(job, seq, result, practice)
            for i in range(start, end):
                result = completed.pop(i)
                reason = review_exclusions.get(i)
                if reason is not None:
                    self._queue.update(job, i, "excluded", exclusion_reason=reason)
                    continue
                state = {
                    "ERROR": "failed",
                    "ANCHOR_UNCERTAIN": "uncertain",
                    "NOT_BPER": "ignored",
                }.get(result.get("_status"), "done")
                practice = assigned.get(i)
                if practice:
                    state = self._assigned_state(result)
                elif result.get("_practice_view") and state not in {"failed", "ignored"}:
                    state = "conflict" if i in excluded else "unassigned"
                    if state == "unassigned" and result.get("_practice_view") == "list" and not result.get("_practice_number"):
                        state = "browsing"
                if result.get("_timed_out"):
                    state = "timed_out"
                if state in REVIEW_STATES:
                    owner = result.get("_capture_practice") if state in {"failed", "timed_out"} else practice
                    unresolved[i] = _reading_view(result, owner) if state in {"failed", "timed_out", "incomplete"} else None
                self._queue.update(job, i, state, practice)
                if state in {"done", "uncertain"} and practice:
                    self._resolve_replaced_readings_locked(job, i, result, practice)
            self._queue.update_attachability(job, awaiting)
            published.extend(frames)
            self._records[job] = records
        self._record_acquisitions(job, assigned)
        return True

    @staticmethod
    def _assigned_state(result: dict[str, Any]) -> str:
        if result.get("_missing_required_fields") or result.get("_unresolved_view"):
            return "incomplete"
        return "uncertain" if result.get("_status") == "ANCHOR_UNCERTAIN" else "done"

    def _resolve_replaced_readings_locked(self, job: str, sequence: int, result: dict[str, Any], practice: str) -> None:
        """Retire failed reads after a later verified capture of the same view with business data."""
        unresolved = self._unresolved[job]
        target = _reading_view(result, practice)
        if not unresolved or target is None:
            return
        fields = result.get("fields") or {}
        if not any(
            key != "denominazione" and not is_nullish(safe_field(fields, key)["value"])
            for key in fields.keys() & CORRECTABLE_KEYS
        ):
            return
        replaced = [slot for slot, old_target in unresolved.items()
                    if slot < sequence and old_target is not None and target.replaces(old_target)]
        for slot in replaced:
            del unresolved[slot]
            self._queue.mark_replaced(job, slot)

    def _queue_state(self, job: str, sequence: int, state: str) -> None:
        with self._lock:
            self._queue.update(job, sequence, state)

    def queue_snapshot(self, previous: QueueSnapshot | None = None) -> QueueSnapshot:
        """Return display metadata only. Idle refreshes reuse the last snapshot."""
        pid = self._service.pid if self._service is not None else None
        with self._lock:
            if previous is not None and previous.revision == self._queue.revision and previous.pid == pid:
                return previous
            return QueueSnapshot(self._queue.revision, self._worker_limit, pid, self._queue.rows())

    def exclude_reading(self, job: str, sequence: int, reason: str) -> None:
        """Acknowledge one permanently unattributed capture without changing its saved result."""
        reason = reason.strip()
        if not reason:
            raise ValueError("Indica il motivo dell’esclusione.")
        with self._writer:
            with self._lock:
                row = self._queue.finished(job, sequence)
                if (row is None or row.state not in {"unassigned", "conflict"} or row.attachable
                        or sequence not in self._unresolved.get(job, ())):
                    raise ValueError("La lettura selezionata non può più essere esclusa.")
            self._write(f"review_exclusion/{job}/{sequence}",
                        json_bytes({"reason": reason, "at": datetime.now().astimezone().isoformat()}))
            with self._lock:
                self._review_exclusions[job][sequence] = reason
                self._results[job][sequence] = {**self._results[job][sequence], "_operator_excluded": True}
                del self._unresolved[job][sequence]
                self._queue.mark_excluded(row, reason)
        self.practices_updated.emit(job)

    def requeue_job(self, job_id: str) -> bool:
        """No-op stub for local mode."""
        return True

    def pending_extractions(self) -> int:
        """Number of queued frames not yet being processed."""
        return self._pool.pending() if self._pool is not None else 0

    def frames_in_progress(self) -> int:
        """Frames accepted whose result is not exportable yet.

        Unlike pending_extractions() this includes the frames a worker already picked
        up, and finished ones still waiting for an earlier frame to be published.
        """
        with self._lock:
            return sum(self._pending_frames_locked(job_id) for job_id in self._next_capture_sequence)

    def _pending_frames_locked(self, job_id: str) -> int:
        return self._next_capture_sequence.get(job_id, 0) - len(self._results.get(job_id, ()))

    def shutdown(self) -> None:
        """Stop scheduling work. Durable unfinished slots resume on the next launch."""
        with self._writer:
            if self._closed:
                return
            self._closed = True
            if self._history is not None:
                self._history.close()
            if self._pool is not None:
                self._pool.stop()
            if self._service is not None:
                self._service.close()
            if self._store is not None:
                self._store.close()

    # ------------------------------------------------------------------ Data access

    def get_results(self, job_id: str) -> List[Dict[str, Any]]:
        """Return the completed prefix in capture order, including error slots."""
        with self._lock:
            return list(self._results.get(job_id, []))

    def results_since(self, job_id: str, start: int) -> List[Dict[str, Any]]:
        """Return the completed prefix from capture sequence `start` on: what a reader at that cursor has not seen."""
        with self._lock:
            return self._results.get(job_id, [])[start:]

    def practice_count(self, job_id: str) -> int:
        """Practices with at least one value, corrections included: what an export would write."""
        return len(self.get_practices(job_id))

    def get_practices(self, job_id: str) -> tuple[PracticeRecord, ...]:
        """Ready-to-display rows from the last completed merge."""
        with self._lock:
            return self._records.get(job_id, ())

    def get_all_job_ids(self) -> List[str]:
        with self._lock:
            return list(self._next_capture_sequence)

    def capture_counts(self, job: str) -> tuple[int, int]:
        with self._lock:
            return self._next_capture_sequence.get(job, 0), len(self._results.get(job, []))

    def last_accepted_sequence(self, job: str) -> int:
        return self.capture_counts(job)[0] - 1

    # ------------------------------------------------------------------ Sessions, corrections, export

    def session_label(self, job_id: str) -> str:
        """Readable name of a session, e.g. "Sessione 2 · 10:42"."""
        with self._lock:
            return self._label_locked(job_id)

    def _label_locked(self, job_id: str) -> str:
        started = self._started.get(job_id)
        if started is None:
            return f"Sessione {job_id[:8]}"
        ordinal, at = started
        return f"Sessione {ordinal} · {at:%H:%M}"

    def set_correction(self, job_id: str, ndg: str, schema_key: str, value: Optional[str]) -> None:
        """Record the operator's value for one field of one practice (None = cleared)."""
        key = correction_key(ndg)
        if key is None:
            raise ValueError(f"NDG non leggibile: {ndg!r}")
        if schema_key not in CORRECTABLE_KEYS:
            raise ValueError(f"Il campo {schema_key!r} non è correggibile")
        cleaned = clean_correction(value)
        with self._writer:
            before = self._displayed_value(job_id, key, schema_key)
            corrections = self.get_corrections(job_id)
            corrections.setdefault(key, {})[schema_key] = cleaned
            self._save_confirmed_edits(job_id, key, schema_key, corrections)
            self._record_correction(job_id, key, schema_key, before)
        self.practices_updated.emit(job_id)

    def clear_correction(self, job_id: str, ndg: str, schema_key: str) -> None:
        """Drop one correction, restoring the extracted value."""
        key = correction_key(ndg)
        with self._writer:
            before = self._displayed_value(job_id, key or "", schema_key)
            by_ndg = self.get_corrections(job_id)
            fields = by_ndg.get(key or "", {})
            fields.pop(schema_key, None)
            if not fields:
                by_ndg.pop(key or "", None)
            self._save_confirmed_edits(job_id, key or "", schema_key, by_ndg)
            self._record_correction(job_id, key or "", schema_key, before)
        self.practices_updated.emit(job_id)

    def _displayed_value(self, job: str, key: str, schema_key: str) -> Any:
        with self._lock:
            for record in self._records.get(job, ()):
                if record.edit_key == key:
                    return (record.fields.get(schema_key) or {}).get("value")
        return None

    def _record_correction(self, job: str, key: str, schema_key: str, before: Any) -> None:
        """A correction of a numbered practice enters its ledger with the value before and after."""
        if not key.startswith("pef:"):
            return
        after = self._displayed_value(job, key, schema_key)
        practice = key[4:]
        try:
            self._ledger.append(practice, ledger_kinds.CORRECTION, self._operator, {
                "session": job, "session_label": self.session_label(job), "field": schema_key,
                "before": None if before is None else str(before), "after": None if after is None else str(after),
            })
        except Exception as exc:  # noqa: BLE001 - the correction is saved; recovery_error explains the fault
            print(f"[REGISTRO] correzione non registrata pratica={practice} campo={schema_key} ({type(exc).__name__})")
            return
        print(f"[REGISTRO] pratica={practice} correzione campo={schema_key} sessione={self.session_label(job)}")

    def _save_confirmed_edits(self, job: str, ndg: str, key: str, corrections: dict) -> None:
        draft = self.get_cell_draft(job)
        if draft and (draft["ndg"], draft["key"]) == (ndg, key):
            draft = None
        self._save_edits(job, corrections, draft)
        engine = self._engines.get(job)
        if engine is not None:
            engine.refresh(ndg, corrections)
            records = engine.records(exportable_only=True)
            with self._lock:
                self._records[job] = records

    def _save_edits(self, job: str, corrections: dict, draft: Optional[dict]) -> None:
        self._write(f"edits/{job}", json_bytes({"corrections": corrections, "draft": draft}))
        with self._lock:
            self._corrections[job] = corrections
            if draft is None:
                self._drafts.pop(job, None)
            else:
                self._drafts[job] = draft

    def set_cell_draft(self, job: str, ndg: str, key: str, text: str) -> None:
        normalized = correction_key(ndg)
        if normalized is None or key not in CORRECTABLE_KEYS:
            raise ValueError("La cella non è modificabile.")
        draft = {"ndg": normalized, "key": key, "text": text}
        with self._writer:
            self._save_edits(job, self.get_corrections(job), draft)

    def clear_cell_draft(self, job: str) -> None:
        with self._writer:
            if job in self._drafts:
                self._save_edits(job, self.get_corrections(job), None)

    def get_cell_draft(self, job: str) -> Optional[dict[str, str]]:
        with self._lock:
            return dict(self._drafts[job]) if job in self._drafts else None

    def draft_job_ids(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._drafts)

    def navigation_decisions(self, job: str) -> list[dict]:
        with self._lock:
            return [dict(decision) for decision in self._navigation.get(job, [])]

    def record_navigation_decision(self, job: str, ndg: str, page: str, action: str, sequence: int) -> None:
        if action not in {"reopen", "skip", "restore"}:
            raise ValueError("Azione di navigazione non valida.")
        with self._writer:
            decisions = self.navigation_decisions(job)
            decisions.append(dict(ndg=ndg, page=page, action=action, sequence=sequence))
            self._write(f"navigation/{job}", json_bytes(decisions))
            with self._lock:
                self._navigation[job] = decisions

    def get_corrections(self, job_id: str) -> Dict[str, Dict[str, Optional[str]]]:
        with self._lock:
            return self._corrections_locked(job_id)

    def _corrections_locked(self, job_id: str) -> Dict[str, Dict[str, Optional[str]]]:
        return {ndg: dict(fields) for ndg, fields in self._corrections.get(job_id, {}).items()}

    def get_column_labels(self) -> Dict[str, str]:
        with self._lock:
            return dict(self._column_labels)

    def set_column_label(self, schema_key: str, label: str) -> None:
        """Rename a column for every export (an empty label restores the canonical name)."""
        if schema_key not in FIELD_KEYS:
            raise ValueError(f"Colonna sconosciuta: {schema_key!r}")
        cleaned = clean_correction(label)
        with self._writer:
            labels = self.get_column_labels()
            if cleaned:
                labels[schema_key] = cleaned
            else:
                labels.pop(schema_key, None)
            self._write("labels", json_bytes(labels))
            with self._lock:
                self._column_labels = labels

    def export_status(self, job_id: str) -> ExportStatus:
        with self._lock:
            records = self._records.get(job_id, ())
            pending = self._pending_frames_locked(job_id)
            unresolved = len(self._unresolved.get(job_id, ()))
            exported = self._exported.get(job_id)
            labels = dict(self._column_labels)
        loose = _unnumbered(records)
        fingerprint = _fingerprint(loose, labels)
        outdated = bool(loose and exported and (
            exported.removeprefix(_PARTIAL_EXPORT_PREFIX) != fingerprint
            or (exported.startswith(_PARTIAL_EXPORT_PREFIX) and not (pending or unresolved))
        ))
        outdated = outdated or any(self._practice_outdated(number, require_export=True)
                                   for number in self.numbered_practices(job_id))
        return ExportStatus(len(records), pending, outdated, unresolved)

    def export_coverage(self, job_id: str) -> tuple[PracticeCoverage, ...]:
        """Preview required views for the numbered practices captured in this session."""
        with self._lock:
            snapshot = self._coverage_snapshot_locked(job_id, self._records.get(job_id, ()))
        return self._coverage(*snapshot) if snapshot is not None else ()

    def _coverage_snapshot_locked(
        self, job_id: str, records: Sequence[PracticeRecord],
    ) -> tuple[tuple[str, ...], tuple[dict, ...], tuple[dict, ...]] | None:
        """Practice numbers, results and decisions to rebuild the coverage of `records` outside the lock."""
        if self._pages is None or self._job_processes.get(job_id, self.workflow.id) != self.workflow.id:
            return None
        numbers = tuple(record.practice_number for record in records if record.practice_number is not None)
        if not numbers:
            return None
        return numbers, tuple(self._results.get(job_id, ())), tuple(self._navigation.get(job_id, ()))

    def _coverage(
        self, numbers: tuple[str, ...], results: tuple[dict, ...], decisions: tuple[dict, ...],
    ) -> tuple[PracticeCoverage, ...]:
        navigation = CaptureNavigation(self._pages.acquirable("ml"), self.workflow)
        navigation.update(results, decisions)
        return navigation.mandatory_coverage(numbers)

    def export_workbook(self, job_id: str, path: str, *, allow_pending: bool = True) -> int:
        """Write the session workbook of the rows without a practice number and return their count."""
        return self.export_workbook_with_status(job_id, path, allow_pending=allow_pending).written

    def export_workbook_with_status(
        self, job_id: str, path: str, *, allow_pending: bool = True,
    ) -> ExportReceipt:
        """Write the unversioned session workbook: only rows not attributed to a PEF number (ADR 0057).

        A numbered practice is exported by `export_practice()`, one versioned file per practice.
        Exports from one snapshot and remembers *its* fingerprint, so a result that
        lands mid-export keeps the session marked as not exported.
        """
        with self._lock:
            records = _unnumbered(self._records.get(job_id, ()))
            receipt = ExportReceipt(len(records), self._pending_frames_locked(job_id),
                                    len(self._unresolved.get(job_id, ())))
            if not allow_pending and receipt.partial:
                if receipt.unresolved:
                    raise ExportPendingError("Ci sono letture da verificare in Coda. Controllale oppure scegli Esporta parziale.")
                raise ExportPendingError("Ci sono nuove letture in sospeso. Attendi oppure scegli Esporta parziale.")
            labels = dict(self._column_labels)
        # The workbook itself says it is partial: the file name alone does not travel with its contents.
        write_workbook(records, build_columns(labels), path, ExportNotice(receipt.pending, receipt.unresolved))
        if self._export_only:
            return receipt
        fingerprint = _fingerprint(records, labels)
        if fingerprint is not None and receipt.partial:
            fingerprint = _PARTIAL_EXPORT_PREFIX + fingerprint
        with self._writer:
            try:
                self._write(f"export/{job_id}", json_bytes(fingerprint))
            except OSError:
                # The workbook was committed. Keep the previous export marker and
                # let recovery_error explain the journal fault to the operator.
                return receipt
            with self._lock:
                self._exported[job_id] = fingerprint
        return receipt

    def unexported_jobs(self) -> List[str]:
        """Sessions whose loose rows differ from their last export, or with a practice not exported as it is now."""
        with self._lock:
            labels = dict(self._column_labels)
            snapshot = [
                (job_id, records, self._exported.get(job_id), bool(self._unresolved.get(job_id)))
                for job_id, records in self._records.items()
            ]
        pending = []
        for job_id, records, exported, unresolved in snapshot:
            fingerprint = _fingerprint(_unnumbered(records), labels)
            loose = fingerprint is not None and (fingerprint != exported.removeprefix(_PARTIAL_EXPORT_PREFIX)
                                                 if exported else True)
            loose = loose or bool(fingerprint is not None and unresolved)
            if loose or any(self._practice_outdated(record.practice_number, require_export=False)
                            for record in records if record.practice_number):
                pending.append(job_id)
        return pending

    # ------------------------------------------------------------------ Practices across sessions (ADR 0056, 0057)

    def numbered_practices(self, job_id: str) -> tuple[str, ...]:
        """PEF numbers with a row in this session, in row order."""
        with self._lock:
            return tuple(dict.fromkeys(record.practice_number for record in self._records.get(job_id, ())
                                       if record.practice_number))

    def unnumbered_count(self, job_id: str) -> int:
        with self._lock:
            return len(_unnumbered(self._records.get(job_id, ())))

    def _parts_locked(self, practice: str) -> tuple[list[SessionPart], list[tuple[str, str, str]]]:
        excluded = self._ledger.excluded_sessions(practice)
        parts, left_out = [], []
        for job in sorted(self._records, key=lambda item: self._started.get(item, (0,))[0]):
            for record in self._records[job]:
                if record.practice_number != practice:
                    continue
                label = self._label_locked(job)
                if job in excluded:
                    left_out.append((job, label, excluded[job]))
                else:
                    parts.append(SessionPart(job, self._started.get(job, (0,))[0], label, record))
        return parts, left_out

    def practice_sessions(self, practice: str) -> tuple[tuple[str, str, Optional[str]], ...]:
        """(session, label, exclusion reason or None) of every session that captured the practice."""
        with self._lock:
            parts, excluded = self._parts_locked(practice)
        rows = [(part.job, part.label, None) for part in parts] + list(excluded)
        with self._lock:
            return tuple(sorted(rows, key=lambda row: self._started.get(row[0], (0,))[0]))

    def practice_status(self, practice: str) -> PracticeStatus:
        """What a complete export of the practice still needs, over all its admitted sessions."""
        with self._lock:
            parts, excluded = self._parts_locked(practice)
            jobs = [part.job for part in parts]
            pending = sum(1 for job in jobs for owner in self._queue.active_practices(job) if owner in (None, practice))
            unresolved = sum(1 for job in jobs for view in self._unresolved.get(job, {}).values()
                             if view is None or view.practice in (None, practice))
            draft = any((self._drafts.get(job) or {}).get("ndg") == f"pef:{practice}" for job in jobs)
            snapshots = [snapshot for job in jobs
                         if (snapshot := self._coverage_snapshot_locked(job, [part.record for part in parts
                                                                               if part.job == job]))]
        missing: set[str] | None = None
        ordered: list[str] = []
        for _, results, decisions in snapshots:
            for item in self._coverage((practice,), results, decisions):
                ordered = ordered or [name for name in item.missing]
                missing = set(item.missing) if missing is None else missing & set(item.missing)
        unavailable = self._ledger.unavailable_views(practice)
        views = tuple(name for name in ordered if missing and name in missing and name not in unavailable)
        contradictions = merge_sessions(practice, parts)[1] if parts else ()
        return PracticeStatus(
            practice, tuple((part.job, part.label) for part in parts), tuple(excluded), pending, unresolved, views,
            tuple((view, str(entry.data.get("reason") or ""), entry.operator) for view, entry in unavailable.items()),
            contradictions, draft,
        )

    def practice_record(self, practice: str) -> Optional[PracticeRecord]:
        with self._lock:
            parts, _ = self._parts_locked(practice)
        return merge_sessions(practice, parts)[0] if parts else None

    def practice_history(self, practice: str) -> tuple[LedgerEntry, ...]:
        """The practice ledger, oldest first: acquisitions, corrections, decisions, sessions and exports."""
        return self._ledger.entries(practice)

    def practice_versions(self, practice: str) -> tuple[ledger_kinds.ExportVersion, ...]:
        return self._ledger.versions(practice)

    def _practice_outdated(self, practice: Optional[str], *, require_export: bool) -> bool:
        if not practice:
            return False
        record = self.practice_record(practice)
        if record is None or not has_content(record):
            return False
        previous = self._ledger.last_written_values(practice)
        if previous is None:
            return not require_export
        return dict(previous) != exported_values(record)

    def _decide(self, practice: str, kind: str, data: dict[str, Any]) -> None:
        if not is_practice_number(practice):
            raise ValueError("Numero pratica non valido.")
        with self._writer:
            self._ledger.append(practice, kind, self._operator, data)
        print(f"[REGISTRO] pratica={practice} {kind}")
        with self._lock:
            jobs = [job for job, records in self._records.items()
                    if any(record.practice_number == practice for record in records)]
        for job in jobs:
            self.practices_updated.emit(job)

    def exclude_session(self, practice: str, job: str, reason: str) -> None:
        """Leave a session out of the practice (an NDG that disagrees); `readmit_session()` undoes it."""
        reason = (reason or "").strip()
        if not reason:
            raise ValueError("Indica il motivo dell’esclusione.")
        if job not in {row[0] for row in self.practice_sessions(practice)}:
            raise ValueError("La sessione non contiene la pratica.")
        if job in self._ledger.excluded_sessions(practice):
            raise ValueError("La sessione è già esclusa.")
        self._decide(practice, ledger_kinds.SESSION_EXCLUDED,
                     {"session": job, "session_label": self.session_label(job), "reason": reason})

    def readmit_session(self, practice: str, job: str, reason: str = "") -> None:
        if job not in self._ledger.excluded_sessions(practice):
            raise ValueError("La sessione non è esclusa.")
        self._decide(practice, ledger_kinds.SESSION_READMITTED,
                     {"session": job, "session_label": self.session_label(job), "reason": (reason or "").strip()})

    def declare_view_unavailable(self, practice: str, view: str, reason: str) -> None:
        """A mandatory view that the bank application does not show for this practice."""
        reason = (reason or "").strip()
        if not reason:
            raise ValueError("Indica il motivo per cui la vista non è disponibile.")
        if view not in self.practice_status(practice).missing_views:
            raise ValueError("La vista non è tra quelle obbligatorie mancanti.")
        self._decide(practice, ledger_kinds.VIEW_UNAVAILABLE, {"view": view, "reason": reason})

    def _version_stamp(self, practice: str, version: Optional[int], export_id: str, kind: str, at: str,
                       reason: Optional[str], parts: Sequence[SessionPart], acquisitions: tuple[int, ...],
                       status: PracticeStatus, values: dict[str, Any]) -> VersionStamp:
        labels = self.get_column_labels()

        def label(key: str) -> str:
            return labels.get(key) or CANONICAL_FIELD_DEFINITIONS[key]["display_name"]

        history, changes = [], []
        previous: Optional[dict] = None
        for item in self._ledger.versions(practice):
            current = item.version == version
            outcome = "questa versione" if current else item.outcome
            history.append((f"v{item.version}", item.at, item.operator, item.windows_user, item.kind.upper(),
                            item.reason or "", outcome, ", ".join(item.sessions),
                            ", ".join(f"g{g}" for g in item.acquisitions), item.export_id))
            if not item.written:
                continue
            for key, before, after in changed_fields(previous, item.values):
                changes.append((f"v{item.version}", label(key), before, after))
            previous = dict(item.values)
        if version is None:
            for key, before, after in changed_fields(previous, values):
                changes.append(("non registrato", label(key), before, after))
        operator = self._operator
        unavailable = tuple((view, str(entry.data.get("reason") or ""), entry.operator, entry.at)
                            for view, entry in self._ledger.unavailable_views(practice).items())
        contradictions = tuple(
            f"{label(item.field)}: corretto in «{item.corrected}» ({item.corrected_in}), letto «{item.read}» "
            f"({item.read_in})" for item in status.contradictions)
        return VersionStamp(
            practice, version, export_id, self._store.identity if self._store is not None else "", kind,
            operator.name if operator else "", operator.windows_user if operator else "", at, reason,
            tuple(part.label for part in parts), acquisitions, tuple(history), tuple(changes), unavailable,
            tuple((label_, reason_) for _, label_, reason_ in status.excluded), contradictions,
        )

    def export_practice(
        self, practice: str, directory: str | Path, *, partial_reason: Optional[str] = None,
        emergency: bool = False, unregistered: bool = False,
    ) -> PracticeExportReceipt:
        """Write `pratica-<N>_v<K>.xlsx` from every admitted session of the practice (ADR 0056, 0057).

        Ordinary export: complete only, otherwise PracticeIncompleteError lists what is missing.
        `partial_reason` makes a partial version (reason mandatory). `emergency` is the command-line export.
        The version is started in the ledger before the file is written and confirmed with its SHA-256 after;
        a version left unconfirmed reads as an unknown outcome. `unregistered` writes a marked file when the
        archive cannot record it; the export is reconciled at the next start.
        """
        if self._require_operator and self._operator is None:
            raise RuntimeError("Indica l'operatore prima di esportare.")
        if not is_practice_number(practice):
            raise ValueError("Numero pratica non valido.")
        directory = Path(directory)
        with self._writer:
            status = self.practice_status(practice)
            with self._lock:
                parts, _ = self._parts_locked(practice)
            if not parts:
                raise ValueError("Nessuna sessione ammessa contiene la pratica.")
            record, _ = merge_sessions(practice, parts)
            if not has_content(record):
                raise ValueError("Non c'è ancora niente da esportare per questa pratica.")
            reason = (partial_reason or "").strip() or None
            if emergency:
                kind = ledger_kinds.EMERGENCY
                reason = reason or "Esportazione di emergenza"
            elif partial_reason is not None:
                if not reason:
                    raise ValueError("Indica il motivo dell'export parziale.")
                kind = ledger_kinds.PARTIAL
            else:
                if not status.complete:
                    raise PracticeIncompleteError(status)
                kind = ledger_kinds.COMPLETE
            values = exported_values(record)
            previous = self._ledger.last_written_values(practice)
            changed = tuple(key for key, _, _ in changed_fields(previous, values))
            export_id = uuid.uuid4().hex
            at = utc_now()
            jobs = [part.job for part in parts]
            acquisitions = self._ledger.acquisitions(practice, jobs)
            version: Optional[int] = None
            if unregistered:
                suffix = "emergenza-non-registrata" if emergency else "non-registrato"
                file_name = f"pratica-{practice}_{suffix}-{export_id[:8]}.xlsx"
            else:
                version = self._ledger.next_version(practice)
                file_name = f"pratica-{practice}_v{version}.xlsx"
            path = directory / file_name
            if path.exists():
                raise FileExistsError(f"Esiste già {path}. L'export non sovrascrive un file.")
            if version is not None:
                try:
                    self._ledger.append(practice, ledger_kinds.EXPORT_STARTED, self._operator, {
                        "v": version, "export_id": export_id, "export_kind": kind, "file_name": file_name,
                        "reason": reason, "sessions": [part.label for part in parts], "session_ids": jobs,
                        "acquisitions": list(acquisitions), "values": values,
                        "archive": self._store.identity if self._store is not None else "",
                    })
                except Exception as exc:
                    raise LedgerUnavailableError(
                        "L'archivio non registra l'export. Puoi esportare un file NON REGISTRATO.") from exc
            stamp = self._version_stamp(practice, version, export_id, kind, at, reason, parts, acquisitions,
                                        status, values)
            notice = ExportNotice(status.pending, status.unresolved,
                                  ((practice, status.missing_views),) if status.missing_views else (),
                                  reason if kind != ledger_kinds.COMPLETE else None)
            try:
                digest = write_workbook([record], build_columns(self.get_column_labels()), str(path), notice, stamp,
                                        overwrite=False)
            except BaseException as exc:
                if version is not None:
                    try:
                        self._ledger.append(practice, ledger_kinds.EXPORT_FAILED, self._operator,
                                            {"v": version, "export_id": export_id, "error": type(exc).__name__})
                    except Exception:  # noqa: BLE001 - the version stays as an unknown outcome
                        pass
                raise
            confirmed = True
            if version is not None:
                try:
                    self._ledger.append(practice, ledger_kinds.EXPORT_CONFIRMED, self._operator,
                                        {"v": version, "export_id": export_id, "sha256": digest})
                except Exception:  # noqa: BLE001 - the history shows the version with an unknown outcome
                    confirmed = False
            else:
                confirmed = False
                self._leave_unregistered_marker(practice, export_id, file_name, kind, reason, at, digest)
        print(f"[EXPORT] pratica={practice} versione={'v' + str(version) if version else 'non registrata'} "
              f"tipo={kind} operatore={self._operator.name if self._operator else '-'} "
              f"esito={'confermato' if confirmed else 'da riconciliare' if version is None else 'esito ignoto'} "
              f"campi_cambiati={','.join(changed) or '-'}")
        return PracticeExportReceipt(str(path), practice, version, export_id, kind, confirmed, changed,
                                     len(status.contradictions))

    def _leave_unregistered_marker(self, practice: str, export_id: str, file_name: str, kind: str,
                                   reason: Optional[str], at: str, digest: str) -> None:
        """A small note, without field values, for the next start to record the export in the ledger."""
        if self._store is None:
            return
        directory = Path(self._store.replica_directory) / UNREGISTERED_DIRECTORY
        operator = self._operator
        try:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            (directory / f"{export_id}.json").write_text(json.dumps({
                "practice": practice, "export_id": export_id, "file_name": file_name, "export_kind": kind,
                "reason": reason, "at": at, "sha256": digest,
                "exported_by": operator.name if operator else "",
                "exported_by_windows_user": operator.windows_user if operator else "",
            }, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            print(f"[REGISTRO] promemoria dell'export non registrato non scritto ({type(exc).__name__})")


def _unnumbered(records: Sequence[PracticeRecord]) -> tuple[PracticeRecord, ...]:
    """Rows not attributed to a PEF number keep the unversioned session export (ADR 0057)."""
    return tuple(record for record in records if not record.practice_number)
