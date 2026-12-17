"""LocalExtractionClient — bridges BPERCaptureWorker to the offline OCRia-nano + LiLT reader."""

from __future__ import annotations

import dataclasses
import errno
import hashlib
import json
import logging
import math
import os
import sys
import threading
import uuid
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple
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

from capture_navigation import (
    CaptureNavigation, ViewEvent, counts_as_view_capture, declared_mandatory_views,
    missing_mandatory_views,
)
from excel_export import ColumnSpec, ExportNotice, build_columns, write_workbook
from extraction_pool import DaemonThreadPool
from extraction_service import ExtractionService, ImageReader, worker_limit
from operator_identity import clean_operator_name, clean_text, windows_account
from page_registry import PageRegistry
from practice_consolidation import (
    CORRECTABLE_KEYS, PracticeEngine, PracticeRecord, consolidate_practice, correction_key, has_content,
)
from practice_versions import (
    KIND_COMPLETE, LEDGER_PREFIX, MIGRATION_SNAPSHOT_FAILED, OUTCOME_FAILED,
    OUTCOME_WRITTEN, contradicted_corrections,
    GrabSlot, Planned, PracticeExportStatus, PracticeHistory, PracticeLedger, PracticeSession, ReadingExclusion,
    SessionRef, UtcClock, ViewDecision, build_history, correction_log_line, effective_corrections,
    exclusion_log_line, grab_log_line, grab_outcome, is_practice_number, migration_log_line, operator_log_line, outcome_log_line,
    parse_ledger_key, parse_stamp, practice_file_name, practice_fingerprint, readmission_log_line, restore_log_line,
    reservation_log_line, row_values, utc_text, version_sheet,
)
from screen_workflow import load_installed_workflow, missing_required_fields
from session_frames import (
    CaptureOrigin, CaptureStamp, encode_pixels, json_bytes, pack_pending, pending_metadata, pending_origin,
    unpack_pending,
)
from text_views import FIDI_PAGE, TEXT_VIEW_PAGES, text_view_page
from work_queue import EXCLUDABLE_STATES, REVIEW_STATES, QueueSnapshot, WorkQueue

PARALLEL_WORKERS = int(os.getenv("PARALLEL_WORKERS", "4"))
MAX_IN_MEMORY_FRAMES = 4

logger = logging.getLogger(__name__)


def _close_owned_image(img: Image.Image | None, *, context: str) -> None:
    close = getattr(img, "close", None)
    if not callable(close):
        return
    try:
        close()
    except OSError:
        logger.debug("Failed to close owned frame image (%s)", context, exc_info=True)


class _LiveFrame(NamedTuple):
    image: Image.Image
    page_no: int
    page_type: str
    confidence: float
    practice_view: str
    context: int | None
    practice: str | None
    header_signature: str | None
    view_from_text: bool
    stamp: CaptureStamp | None
    origin: CaptureOrigin | None = None

# Excel refuses cells longer than this, so a pasted text is cut here.
MAX_CORRECTION_LENGTH = 32767


def _checked_result(result: dict) -> dict:
    """Reject unusable field payloads before they can enter the ordered merge."""
    fields = result.get("fields", {})
    try:
        number = result.get("_practice_number")
        if number is not None and not is_practice_number(number):
            raise ValueError("Numero pratica non valido.")
        if not isinstance(fields, dict):
            raise ValueError("Formato dei campi non valido.")
        for key in fields.keys() & FIELD_KEYS:
            field = fields[key]
            if not isinstance(field, dict):
                raise ValueError("Formato del campo non valido.")
            value = field.get("value")
            if value is not None and (type(value) not in (str, int, float)
                                      or isinstance(value, float) and not math.isfinite(value)):
                raise ValueError("Valore del campo non valido.")
            confidence = field.get("confidence", 0.0)
            if isinstance(confidence, bool) or not 0.0 <= float(confidence) <= 1.0:
                raise ValueError("Confidenza del campo non valida.")
    except (TypeError, ValueError, OverflowError) as exc:
        return {**result, "fields": {}, "_practice_number": None, "_status": "ERROR", "_error": str(exc)}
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
    shown = result.get("_screen") if isinstance(result.get("_screen"), dict) else {}

    print(
        f"[EXTRACT] job={job_id} screen={result.get('screen_id')!r} "
        f"page={result.get('_page_type')!r} status={result.get('_status')} "
        # What the text shows (ADR 0050), beside the page the reading was given.
        f"shows={shown.get('application')}/{shown.get('page')}/{shown.get('phase')} "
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

    @property
    def partial(self) -> bool:
        return bool(self.pending or self.unresolved)


class ExportPendingError(RuntimeError):
    """The export is refused while readings are pending or to review: there is no partial export (ADR 0058)."""


class PracticeExportBlocked(ExportPendingError):
    """The practice is not complete, so its ordinary export would not be the whole practice (ADR 0056)."""

    def __init__(self, status: PracticeExportStatus) -> None:
        self.status = status
        super().__init__(f"La pratica {status.number} non è completa e resta in lavorazione: "
                         + " ".join(status.blocker_lines()))


class OperatorRequired(ValueError):
    """The operator who was working left the question unanswered: nothing is signed until a name is given (ADR 0057)."""

    def __init__(self) -> None:
        super().__init__("Operatore non indicato. Premi «Cambia operatore» e inserisci nome e cognome per continuare.")


class PracticeExportReceipt(NamedTuple):
    """One export of a practice: its version (None for an unregistered copy) and file."""

    number: str
    version: int | None
    kind: str
    path: Path
    identical_to: int | None
    outcome_recorded: bool


_PARTIAL_EXPORT_PREFIX = "partial:"
_PEF_PREFIX = "pef:"


def _pef_number(key: str | None) -> str | None:
    """The practice number of a pef:<number> correction key; None for a legacy NDG key."""
    return key[len(_PEF_PREFIX):] if key is not None and key.startswith(_PEF_PREFIX) else None


def _text_of(value: Any) -> str | None:
    """A cell value as the workbook writes it: text, or None for an empty cell."""
    text = None if value is None else str(value)
    return text if text is not None and text.strip() else None


def _legacy_records(records: Sequence[PracticeRecord]) -> tuple[PracticeRecord, ...]:
    """Rows without a PEF number: the only rows the session workbook still writes (ADR 0056)."""
    return tuple(record for record in records if record.practice_number is None)


@dataclasses.dataclass
class _Migration:
    """First live start on a store without grab ledgers: one historical copy first, then counts for the log."""

    snapshot_taken: bool = False
    sessions: set[str] = dataclasses.field(default_factory=set)
    practices: set[str] = dataclasses.field(default_factory=set)
    grabs: int = 0


# Memos of copies written while the store could not record a version (ADR 0057).
UNREGISTERED_MEMOS = "export-non-registrati"


def _session_ref(job: str, payload: Any) -> SessionRef:
    """A stored session record; the [ordinal, local time] shape predates the recorded operator."""
    if isinstance(payload, list) and len(payload) == 2:
        ordinal, timestamp = payload
        started = datetime.fromisoformat(timestamp).astimezone(timezone.utc)
        operator = account = None
    elif isinstance(payload, dict) and payload.get("v") == 2 and set(payload) - {"account"} == {
            "v", "ordinal", "started", "operator"}:
        ordinal, started, operator = payload["ordinal"], parse_stamp(payload["started"]), payload["operator"]
        account = payload.get("account")
    else:
        raise ValueError("Formato della sessione non riconosciuto.")
    if isinstance(ordinal, bool) or not isinstance(ordinal, int) or ordinal < 1:
        raise ValueError("Numero della sessione non valido.")
    if operator is not None and not isinstance(operator, str):
        raise ValueError("Operatore della sessione non valido.")
    if account is not None and not isinstance(account, str):
        raise ValueError("Utente Windows della sessione non valido.")
    return SessionRef(job, ordinal, started, operator, account)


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
        max_ram_frames: Optional[int] = None,
        operator: str | None = None,
        clock: UtcClock | None = None,
    ) -> None:
        super().__init__(parent)
        self._export_only = export_only
        if export_only and recovery_dir is None:
            raise ValueError("L'esportazione di recupero richiede un archivio esistente.")
        # The operator recorded with every capture, edit, decision and export (ADR 0057).
        self._operator = clean_operator_name(operator) if operator is not None else None
        # Once a name was given, every signed action needs one: a withdrawn name refuses them (ADR 0057).
        self._operator_declared = self._operator is not None
        self._clock = clock or UtcClock()
        if self._operator is not None:
            print(operator_log_line(self._operator))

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
        default_ram_limit = min(self._worker_limit, MAX_IN_MEMORY_FRAMES)
        self._max_ram_frames = default_ram_limit if max_ram_frames is None else max(0, int(max_ram_frames))
        self._ram_retained = 0
        self._ram_frames: dict[tuple[str, int], _LiveFrame] = {}
        # The catalog names Gestione Fidi views read from the text and brings saved page names up to date.
        self._pages = _page_catalog()
        self.workflow = load_installed_workflow()
        # The views a complete practice export needs, matched by page name in every session (ADR 0056).
        self._mandatory_views = (CaptureNavigation(self._pages.acquirable("ml"), self.workflow).mandatory_view_names()
                                 if self._pages is not None else ())
        self._workflow_has_steps = any(application.steps for application in self.workflow.applications)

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
        # every export, each session (ordinal, UTC start, operator) and the fingerprint
        # of what each legacy session last exported.
        self._corrections: Dict[str, Dict[str, Dict[str, Optional[str]]]] = {}
        self._column_labels: Dict[str, str] = {}
        self._sessions: dict[str, SessionRef] = {}
        self._exported: Dict[str, Optional[str]] = {}
        self._drafts: dict[str, dict[str, str]] = {}
        self._navigation: dict[str, list[dict]] = {}
        self._review_exclusions: dict[str, dict[int, str]] = defaultdict(dict)
        # (UTC time, operator) of each review exclusion; None for exclusions saved before they were recorded.
        self._exclusion_records: dict[str, dict[int, tuple[str | None, str | None]]] = defaultdict(dict)
        # Incomplete readings the operator accepted as they are: reason, time and operator per slot.
        self._acceptances: dict[str, dict[int, tuple[str, str | None, str | None]]] = defaultdict(dict)

        # Practices across sessions (ADR 0056, 0057). Each practice's ledger of grabs,
        # corrections, session decisions and export versions; the readings each session's
        # engine absorbed per practice, in absorption order; the practice each attributed
        # reading belongs to now; per practice, the attributed readings of each session;
        # the practice of each slot still in flight, as captured; the cross-session rows.
        self._ledgers: dict[str, PracticeLedger] = {}
        self._absorbed: dict[str, dict[str, list[tuple[int, dict]]]] = defaultdict(dict)
        self._slot_owner: dict[tuple[str, int], str] = {}
        self._attributed: dict[str, dict[str, set[int]]] = defaultdict(dict)
        self._in_flight_practice: dict[str, dict[int, str | None]] = defaultdict(dict)
        self._practice_rows: dict[str, PracticeRecord] = {}
        # Practices with attributed readings whose grab numbering has not been committed yet.
        self._unnumbered: set[str] = set()
        self._migration: _Migration | None = None
        self._writer = threading.RLock()
        self._closed = False
        self._store = None
        self._history = None
        self._recovery_dir = Path(recovery_dir) if recovery_dir is not None else None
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
                self._recover_sessions()
                if not export_only:
                    self._record_restore(Path(recovery_dir))
                    self._record_unregistered_copies(Path(recovery_dir) / UNREGISTERED_MEMOS)
            except Exception as exc:
                self.shutdown()
                raise OSError(f"Archivio delle sessioni non disponibile. {exc}") from exc

    def _record_unregistered_copies(self, directory: Path) -> None:
        """Copies written while the store failed: each memo becomes a ledger entry, then is removed."""
        memos = sorted(directory.glob("*.json")) if directory.is_dir() else []
        at = self._clock.stamp()
        for memo in memos:
            try:
                data = json.loads(memo.read_text(encoding="utf-8"))
                number = str(data["number"])
                with self._lock:
                    ledger = self._ledgers.get(number) or PracticeLedger(number)
                plan = ledger.plan_unregistered(data["file"], data["written_at"], data["sha256"], at=at,
                                                operator=data.get("operator"))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f"[VERSIONE] promemoria non leggibile {memo.name}: {type(exc).__name__}")
                continue
            try:
                self._write_many(plan.changes)
            except (OSError, RuntimeError) as exc:
                print(f"[VERSIONE] copia non registrata ancora da registrare: {type(exc).__name__}")
                return
            with self._lock:
                ledger.apply(plan)
                self._ledgers.setdefault(number, ledger)
            print(f"[VERSIONE] pratica {number} copia non registrata registrata al riavvio · {data['file']}")
            memo.unlink()

    def _record_restore(self, directory: Path) -> None:
        """After --recovery-restore: a «ripristino» entry in every practice, signed by this start's operator."""
        from recovery_history import RESTORE_MARKER

        marker = directory / RESTORE_MARKER
        if not marker.is_file():
            return
        try:
            snapshot = json.loads(marker.read_text(encoding="utf-8"))["snapshot"]
            if not isinstance(snapshot, str) or not snapshot.strip():
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError):
            snapshot = "non registrata"
        at = self._clock.stamp()
        numbers = set(self.practice_numbers())
        with self._lock:
            ledgers = [self._ledgers.get(number) or PracticeLedger(number)
                       for number in sorted(numbers | set(self._ledgers), key=int)]
        planned = [(ledger, ledger.plan_restore(snapshot, at=at, operator=self._operator)) for ledger in ledgers]
        changes = {key: data for _, plan in planned for key, data in plan.changes.items()}
        if changes:
            self._write_many(changes)
        with self._lock:
            for ledger, plan in planned:
                ledger.apply(plan)
                self._ledgers.setdefault(plan.number, ledger)
        for _, plan in planned:
            print(restore_log_line(plan.number, plan.events[0]))
        marker.unlink()

    def _recover_sessions(self) -> None:
        """Load ordered results and defer pending image decoding to the pool."""
        pending = []
        slots: dict[str, set[int]] = defaultdict(set)
        recovered: dict[str, dict[int, dict]] = defaultdict(dict)
        captures: dict[tuple[str, int], tuple[str, str, int | None, str | None]] = {}
        ledgers: dict[str, dict[int, bytes]] = defaultdict(dict)
        for key in self._store.keys():
            data = self._store.read(key)
            if key == "labels":
                self._column_labels = json.loads(data)
                continue
            kind, job, *tail = key.split("/")
            if kind == "session":
                self._sessions[job] = _session_ref(job, json.loads(data))
                self._clock.observe(self._sessions[job].stamp)
            elif kind == "practice":
                number, index = parse_ledger_key(key)
                ledgers[number][index] = data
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
                for decision in self._navigation[job]:
                    if isinstance(decision, dict) and decision.get("at") is not None:
                        self._clock.observe(decision["at"])
            elif kind == "review_exclusion":
                exclusion = json.loads(data)
                reason = exclusion["reason"]
                if not isinstance(reason, str) or not reason.strip():
                    raise ValueError("Motivo dell'esclusione non valido.")
                at, operator = exclusion.get("at"), exclusion.get("operator")
                if at is not None:
                    self._clock.observe(at)
                if operator is not None and not isinstance(operator, str):
                    raise ValueError("Operatore dell'esclusione non valido.")
                self._review_exclusions[job][int(tail[0])] = reason
                self._exclusion_records[job][int(tail[0])] = at, operator
            elif kind == "review_acceptance":
                acceptance = json.loads(data)
                reason, at, operator = acceptance["reason"], acceptance.get("at"), acceptance.get("operator")
                if not isinstance(reason, str) or not reason.strip():
                    raise ValueError("Motivo dell'accettazione non valido.")
                if operator is not None and not isinstance(operator, str):
                    raise ValueError("Operatore dell'accettazione non valido.")
                if at is not None:
                    self._clock.observe(at)
                self._acceptances[job][int(tail[0])] = reason, at, operator
            elif kind == "frame":
                sequence = int(tail[0])
                slots[job].add(sequence)
                if data.startswith(b"P1\n"):
                    pending.append((job, sequence))
                    number, page, _, view, context, practice, _, _, stamp = pending_metadata(data)
                    origin = pending_origin(data)
                    if origin is not None:
                        self._clock.observe(origin.captured_at)
                    process = stamp.process_id if stamp is not None else None
                    page = self._current_page_name(page) or f"pagina {number}"
                elif data.startswith(b"R1\n"):
                    result = json.loads(data[3:])
                    if result["_capture_sequence"] != sequence:
                        raise ValueError("Progressivo del risultato incoerente.")
                    if result.get("_captured_at") is not None:
                        self._clock.observe(result["_captured_at"])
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
        for job, exclusions in self._review_exclusions.items():
            for sequence in exclusions:
                if sequence not in recovered[job]:
                    raise ValueError("Esclusione senza una lettura archiviata.")
                recovered[job][sequence]["_operator_excluded"] = True
        for job, acceptances in self._acceptances.items():
            for sequence in acceptances:
                if sequence not in recovered[job]:
                    raise ValueError("Accettazione senza una lettura archiviata.")
                recovered[job][sequence]["_operator_accepted"] = True
        for number, entries in ledgers.items():
            ledger = PracticeLedger.load(number, entries, jobs=self._sessions)
            for event in ledger.events:
                self._clock.observe(event.at)
            self._ledgers[number] = ledger
        # The first live start of a store without ledgers numbers its readings (ADR 0057).
        if not ledgers and not self._export_only:
            self._migration = _Migration()
        for job in sorted(slots, key=lambda item: self._sessions[item].ordinal if item in self._sessions else 0):
            sequences = slots[job]
            if job not in self._sessions or sequences != set(range(len(sequences))):
                raise ValueError("Sequenza di catture incompleta.")
            self._next_capture_sequence[job] = len(sequences)
            label = self.session_label(job)
            for sequence in range(len(sequences)):
                page, view, context, practice = captures[job, sequence]
                self._queue.accept(job, sequence, label, page, context, practice)
                self._in_flight_practice[job][sequence] = practice
                self._capture_contexts[job] = context, view
            self._publish_completed(job, recovered[job])
        migration, self._migration = self._migration, None
        if migration is not None and migration.grabs:
            print(migration_log_line(len(migration.sessions), len(migration.practices), migration.grabs))
        self.recovered_jobs = tuple(job for job in sorted(slots, key=lambda item: self._sessions[item].ordinal))
        if self._pool is not None:
            for job, sequence in sorted(pending, key=lambda pair: (self._sessions[pair[0]].ordinal, pair[1])):
                self._pool.submit(self._resume_frame, job, sequence)

    def pending_capture_sequences(self, job: str) -> tuple[int, ...]:
        """Slots without a result, excluding completed results held behind a gap."""
        with self._lock:
            prefix = len(self._results.get(job, []))
            completed = self._completed.get(job, {})
            return tuple(slot for slot in range(prefix, self._next_capture_sequence.get(job, 0))
                         if slot not in completed)

    def _run_slot(self, job: str, sequence: int) -> None:
        with self._lock:
            live = self._ram_frames.pop((job, sequence), None)
        if live is None:
            self._resume_frame(job, sequence)
            return
        released = False

        def release_ram() -> None:
            nonlocal released
            if not released:
                released = True
                with self._lock:
                    self._ram_retained = max(0, self._ram_retained - 1)

        try:
            with self._writer:
                if self._closed:
                    _close_owned_image(live.image, context=f"closed:{job}/{sequence}")
                    return
            image = live.image
            page_no, page, confidence = live.page_no, live.page_type, live.confidence
            view, context, practice = live.practice_view, live.context, live.practice
            header, from_text, stamp = live.header_signature, live.view_from_text, live.stamp
            origin = live.origin
            del live
            self._process_frame(
                job, image, page_no, page, confidence, "{}", sequence,
                view, context, practice, header, from_text, stamp, origin,
                on_image_consumed=release_ram,
                owns_image=True,
            )
        finally:
            release_ram()

    def _resume_frame(self, job: str, sequence: int) -> None:
        self._queue_state(job, sequence, "preparing")
        try:
            with self._writer:
                if self._closed:
                    return
                data = self._store.read(f"frame/{job}/{sequence}")
            image, page_no, page, confidence, view, context, practice, header, from_text, stamp = unpack_pending(data)
            origin = pending_origin(data)
        except Exception as exc:
            self._queue_state(job, sequence, "storage_error")
            self._report_recovery_failure(exc)
            return
        self._process_frame(job, image, page_no, page, confidence, "{}", sequence, view, context, practice, header,
                            from_text, stamp, origin, owns_image=True)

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

    def _write_many(self, changes: Mapping[str, bytes | None]) -> None:
        """Commit several keys as one generation of the store; nothing is written when it fails.

        The emergency export may append to a practice's ledger, and nothing else.
        """
        if self._closed:
            raise RuntimeError("Extraction pool has stopped accepting frames")
        if self._export_only and any(not key.startswith(LEDGER_PREFIX) for key in changes):
            raise RuntimeError("L'archivio è aperto per la sola esportazione.")
        if self._store is None or not changes:
            return
        if self.recovery_problem:
            raise OSError(self.recovery_problem)
        try:
            self._store.commit(changes)
        except Exception as exc:
            self._report_recovery_failure(exc)
            raise OSError(self.recovery_problem) from exc
        if self._history is not None:
            self._history.request()

    @property
    def operator(self) -> str | None:
        """The operator now at the workstation; None only for clients built without one or after a refused relaunch."""
        return self._operator

    def set_operator(self, operator: str | None) -> None:
        """«Cambia operatore» and the name asked before each capture: the next events are signed by it (ADR 0057)."""
        name = clean_operator_name(operator) if operator is not None else None
        with self._writer:
            self._operator = name
            self._operator_declared = True
        print(operator_log_line(name) if name is not None else "[OPERATORE] non indicato")

    @property
    def operator_missing(self) -> bool:
        """True after the declared operator was withdrawn: corrections, decisions and exports are refused."""
        return self._operator_declared and self._operator is None

    def _require_operator(self) -> None:
        """Refuse an action the operator signs while no name is given; a client never given one signs "non registrato"."""
        if self.operator_missing:
            raise OperatorRequired()

    # ------------------------------------------------------------------ APIClient-compatible interface

    def _register_job_locked(self, job_id: str) -> None:
        if job_id not in self._sessions:
            ordinal, stamp = len(self._sessions) + 1, self._clock.stamp()
            account = windows_account()
            self._write(f"session/{job_id}", json_bytes({"v": 2, "ordinal": ordinal, "started": stamp,
                                                         "operator": self._operator, "account": account}))
            with self._lock:
                self._sessions[job_id] = SessionRef(job_id, ordinal, parse_stamp(stamp), self._operator, account)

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
        `view_from_text` marks an automatic capture: its page is the one its text shows, and so is its view
        when the page is Elenco Pratiche or Gestione Fidi (ADR 0050).
        """
        # Reserve only accepted slots. A fast completion waits for this lock,
        # so it cannot publish before the sequence has been committed.
        if self.has_recovery and (not job_id or "/" in job_id):
            raise ValueError("Identificativo di sessione non valido.")
        if practice_view not in ("", "list", "detail", "selection", "unknown"):
            raise ValueError("Contesto di navigazione non valido.")
        if header_signature is not None and not isinstance(header_signature, str):
            raise ValueError("Impronta della testata non valida.")
        if not isinstance(view_from_text, bool):
            raise ValueError("Origine della vista non valida.")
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
            origin = CaptureOrigin(self._clock.stamp(), self._operator)
            if pixels is not None:
                payload = pack_pending(pixels, page_no, page_type, confidence, practice_view, context, practice,
                                       header_signature, view_from_text, stamp, origin)
                self._write(f"frame/{job_id}/{sequence}", payload)
            live_image: Image.Image | None = None
            if self.has_recovery:
                with self._lock:
                    want_ram = self._ram_retained < self._max_ram_frames
                if want_ram:
                    try:
                        # Detach pixel ownership from the caller so live RAM matches the P1 checkpoint.
                        live_image = img.copy()
                    except MemoryError:
                        logger.warning(
                            "RAM frame copy skipped under memory pressure; falling back to disk for %s/%s",
                            job_id, sequence,
                        )
            stored_in_ram = False
            try:
                with self._lock:
                    if self.has_recovery:
                        if live_image is not None and self._ram_retained < self._max_ram_frames:
                            self._ram_retained += 1
                            self._ram_frames[job_id, sequence] = _LiveFrame(
                                live_image, page_no, page_type, confidence,
                                practice_view, context, practice, header_signature, view_from_text, stamp,
                                origin,
                            )
                            stored_in_ram = True
                        accepted = self._pool.submit(self._run_slot, job_id, sequence)
                        if not accepted and stored_in_ram:
                            self._ram_frames.pop((job_id, sequence), None)
                            self._ram_retained = max(0, self._ram_retained - 1)
                            stored_in_ram = False
                    else:
                        accepted = self._pool.submit(
                            self._process_frame, job_id, img, page_no, page_type,
                            confidence, fields_json, sequence, practice_view, context, practice,
                            header_signature, view_from_text, stamp, origin,
                        )
                    if not accepted:
                        raise RuntimeError("Extraction pool has stopped accepting frames")
                    self._queue.accept(job_id, sequence, label, page_type or f"pagina {page_no}", context, practice)
                    self._in_flight_practice[job_id][sequence] = practice
                    self._capture_contexts[job_id] = context, practice_view
                    self._next_capture_sequence[job_id] = sequence + 1
                    if stamp is not None:
                        self._job_processes[job_id] = stamp.process_id
            finally:
                if live_image is not None and not stored_in_ram:
                    _close_owned_image(live_image, context=f"unused:{job_id}/{sequence}")

        self.frame_queued.emit(job_id, page_type)
        return sequence

    def _capture_stamp(self, img: Image.Image, name: str, view_from_text: bool) -> CaptureStamp:
        page = self._pages.resolve(name) if self._pages is not None else None
        digest = None
        if page is not None:
            # A reading left to review is replaced by a later capture of the same pixels.
            pixels = hashlib.blake2b(f"{img.mode}:{img.size}".encode(), digest_size=16)
            pixels.update(img.tobytes())
            digest = pixels.hexdigest()
        captured = self.workflow.step_for(page.template) if page is not None else None
        if not view_from_text:
            templates: Sequence[str] = (page.template,) if page is not None else ()
        elif captured is None:
            templates = sorted(self._text_views(name)[1])
        else:
            # The text may name any page on the same side of the practice (ADR 0050).
            templates = [other.prototype_key for application in self.workflow.applications
                         for other in application.steps if other.practice_view == captured.practice_view]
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
        origin: CaptureOrigin | None = None,
        *,
        on_image_consumed: Callable[[], None] | None = None,
        owns_image: bool = False,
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
        finally:
            if owns_image:
                _close_owned_image(img, context=f"{job_id}/{capture_sequence}")
            img = None  # type: ignore[assignment]
            if on_image_consumed is not None:
                on_image_consumed()

        if origin is not None:
            # Frames journaled before the operator was recorded keep neither (legacy grabs).
            result["_captured_at"] = origin.captured_at
            result["_operator"] = origin.operator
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
        view = self._view_read(result, self._page_read(result, page_type)) if view_from_text else None
        if view_from_text:
            page_no, page_type = self._view_from_text(result, view, page_no, page_type)
            result["_unresolved_view"] = view is None
        result["_page_type"] = page_type
        result["_page_no"] = page_no
        result["_page_confidence"] = confidence
        result["_capture_sequence"] = capture_sequence
        if stamp is not None:
            result.update(_process_id=stamp.process_id, _process_revision=stamp.process_revision,
                          _capture_digest=stamp.image_digest)
            if stamp.view_requirements and result.get("_status") not in {"ERROR", "NOT_BPER"}:
                required = next((fields for key, fields in stamp.view_requirements
                                 if not view_from_text or key == view), ())
                missing = missing_required_fields(result, required)
                result["_missing_required_fields"] = list(dict.fromkeys((*missing, *result.get("_code_review", ()))))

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
            changed = self._publish_completed(job_id, {capture_sequence: result})

        for session in changed:
            self.practices_updated.emit(session)
        self.frame_finished.emit(job_id, page_type or screen_id, str(result.get("_status") or "OK"))
        self.result_ready.emit(job_id, dict(result))

    def _current_page_name(self, name: Any) -> Any:
        """A page name saved before the catalog renamed its page, brought to the current name (prompts.json)."""
        return self._pages.current_name(name) if self._pages is not None and isinstance(name, str) else name

    def _text_views(self, page_type: str) -> tuple[str, frozenset[str]]:
        """Where a reading names the view of a frame captured as this page, and the views it may name. A page saved
        before text-based list views (ADR 0050), or one the catalog no longer resolves, is Gestione Fidi: only it was read from the text."""
        page = self._pages.resolve(page_type) if self._pages is not None else None
        return TEXT_VIEW_PAGES[(text_view_page(page.template) if page is not None else None) or FIDI_PAGE]

    def _page_read(self, result: dict[str, Any], page_type: str) -> str | None:
        """The page of a frame captured as `page_type`: the one its text shows, else the captured one (ADR 0050).

        The text may move a frame among the pages of the list or among those of the open practice. A text that
        shows the other side contradicts the capture, and the frame has no page: it is left to review.
        """
        screen = result.get("_screen")
        shown = screen.get("page") if isinstance(screen, dict) else None
        if self._pages is None or not isinstance(shown, str) or result.get("_status") == "ERROR":
            return page_type
        page = self._pages.resolve(page_type)
        captured = self.workflow.step_for(page.template) if page is not None else None
        named = self.workflow.step_for(shown)
        if named is None or captured is None or self._pages.resolve(named.prototype_key) is None:
            return page_type
        return named.prototype_key if named.practice_view == captured.practice_view else None

    def _view_read(self, result: dict[str, Any], page_type: str | None) -> str | None:
        """The view the reader read from the text, among those of a page that has several; a page of one view
        is its own."""
        page = self._pages.resolve(page_type) if self._pages is not None and page_type else None
        if page_type is None or (page is not None and text_view_page(page.template) is None):
            return page.template if page is not None else None
        key, screens = self._text_views(page_type)
        label = result.get(key)
        return label if label in screens else None

    def _view_from_text(
        self, result: dict[str, Any], view: str | None, page_no: int, page_type: str,
    ) -> tuple[int, str]:
        """The page of the view read from the text; a failed or unnamed read keeps the captured view."""
        if result.get("_status") == "ERROR" or view is None or self._pages is None:
            return page_no, page_type
        page = self._pages.resolve(view)
        return (page.order, page.name) if page is not None else (page_no, page_type)

    def _publish_completed(self, job: str, incoming: dict[int, dict]) -> tuple[str, ...]:
        """The single writer merges off the UI lock and publishes the prefix atomically.

        Returns the sessions whose rows changed: this one and every other session holding a
        practice it touched (ADR 0056). Empty when no new prefix was published.
        """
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
            return ()
        frames = [completed[i] for i in range(start, end)]
        excluded: set[int] = set()
        assigned = engine.merge(frames, self._corrections.get(job, {}), excluded=excluded)
        records = engine.records(exportable_only=True)
        awaiting = engine.awaiting_association()
        touched: set[str] = set()
        with self._lock:
            unresolved = self._unresolved[job]
            review_exclusions = self._review_exclusions.get(job, {})
            # The engine absorbs the published row objects themselves, in this order.
            for seq, practice in assigned.items():
                self._absorb_locked(job, practice, seq, published[seq] if seq < start else frames[seq - start])
                touched.add(practice)
            for seq, practice in assigned.items():
                if seq < start:
                    result = published[seq]
                    state = self._assigned_state(result)
                    self._queue.mark_assigned(job, seq, state, practice)
                    if state in {"incomplete", "note_conflict"}:
                        unresolved[seq] = _reading_view(result, practice)
                    else:
                        unresolved.pop(seq, None)
                        self._resolve_replaced_readings_locked(job, seq, result, practice)
            for i in range(start, end):
                result = completed.pop(i)
                self._in_flight_practice[job].pop(i, None)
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
                elif result.get("_note_digit_conflict") and not result.get("_practice_view"):
                    state = "note_conflict"
                elif result.get("_practice_view") and state not in {"failed", "ignored"}:
                    state = "conflict" if i in excluded else "unassigned"
                    if state == "unassigned" and result.get("_practice_view") == "list" and not result.get("_practice_number"):
                        state = "browsing"
                if result.get("_timed_out"):
                    state = "timed_out"
                if state in REVIEW_STATES:
                    owner = result.get("_capture_practice") if state in {"failed", "timed_out"} else practice
                    replaceable = state in {"failed", "timed_out", "incomplete", "note_conflict"}
                    unresolved[i] = _reading_view(result, owner) if replaceable else None
                    # A reading to review belongs to the practice it was captured for, when known.
                    captured_for = result.get("_capture_practice")
                    if not practice and captured_for:
                        self._attribute_locked(job, captured_for, i)
                        touched.add(captured_for)
                acceptance = self._acceptances.get(job, {}).get(i) if state == "accepted" else None
                self._queue.update(job, i, state, practice,
                                   exclusion_reason=acceptance[0] if acceptance is not None else None)
                if state in {"done", "uncertain"} and practice:
                    self._resolve_replaced_readings_locked(job, i, result, practice)
            self._queue.update_attachability(job, awaiting)
            published.extend(frames)
            self._records[job] = records
            for number in touched:
                self._refresh_practice_locked(number)
        if touched and not self._export_only:
            self._number_grabs(touched)
        with self._lock:
            others = {session for number in touched for session in self._holders_locked(number)} - {job}
        return (job, *sorted(others, key=lambda session: self._sessions[session].ordinal))

    @staticmethod
    def _assigned_state(result: dict[str, Any]) -> str:
        if result.get("_note_digit_conflict"):
            return "note_conflict"
        if result.get("_missing_required_fields") or result.get("_unresolved_view"):
            return "accepted" if result.get("_operator_accepted") else "incomplete"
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
        """Close a reading to review that gives nothing: unattributed, in conflict, failed or timed out.

        The reason and the operator are recorded. A failed reading keeps no pixels to read
        again: its error result is saved with the exclusion, so a restart does not retry it.
        """
        self._require_operator()
        reason = reason.strip()
        if not reason:
            raise ValueError("Indica il motivo dell’esclusione.")
        with self._writer:
            with self._lock:
                row = self._queue.finished(job, sequence)
                if (row is None or row.state not in EXCLUDABLE_STATES or row.attachable
                        or sequence not in self._unresolved.get(job, ())):
                    raise ValueError("La lettura selezionata non può più essere esclusa.")
                failed = self._results[job][sequence]
            at = self._clock.stamp()
            changes = {f"review_exclusion/{job}/{sequence}":
                       json_bytes({"reason": reason, "at": at, "operator": self._operator})}
            if row.state in {"failed", "timed_out"}:
                changes[f"frame/{job}/{sequence}"] = b"R1\n" + json_bytes(failed)
            self._write_many(changes)
            with self._lock:
                self._review_exclusions[job][sequence] = reason
                self._exclusion_records[job][sequence] = at, self._operator
                self._results[job][sequence] = {**self._results[job][sequence], "_operator_excluded": True}
                del self._unresolved[job][sequence]
                self._queue.mark_excluded(row, reason)
                others = {session for number in self._reading_owners_locked(job, sequence)
                          for session in self._holders_locked(number)} - {job}
        self.practices_updated.emit(job)
        for session in others:
            self.practices_updated.emit(session)

    def accept_reading(self, job: str, sequence: int, reason: str) -> None:
        """Accept an incomplete reading as it is: its fields count, the empty ones are corrected by hand.

        The reason and the operator are recorded; the reading no longer blocks the export.
        """
        self._require_operator()
        reason = reason.strip()
        if not reason:
            raise ValueError("Indica il motivo per accettare la lettura.")
        with self._writer:
            with self._lock:
                row = self._queue.finished(job, sequence)
                if row is None or row.state != "incomplete" or sequence not in self._unresolved.get(job, ()):
                    raise ValueError("La lettura selezionata non può più essere accettata.")
            at = self._clock.stamp()
            self._write(f"review_acceptance/{job}/{sequence}",
                        json_bytes({"reason": reason, "at": at, "operator": self._operator}))
            with self._lock:
                self._acceptances[job][sequence] = reason, at, self._operator
                # The engine holds this very row: the flag makes it count as the capture of its view.
                self._results[job][sequence]["_operator_accepted"] = True
                del self._unresolved[job][sequence]
                self._queue.mark_accepted(row, reason)
                owners = self._reading_owners_locked(job, sequence)
                for number in owners:
                    self._refresh_practice_locked(number)
                others = {session for number in owners for session in self._holders_locked(number)} - {job}
        self.practices_updated.emit(job)
        for session in others:
            self.practices_updated.emit(session)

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
            if self._pool is not None:
                self._pool.stop()
            with self._lock:
                queued_ram = list(self._ram_frames.items())
                self._ram_frames.clear()
                self._ram_retained = 0
            for (job, sequence), frame in queued_ram:
                _close_owned_image(frame.image, context=f"shutdown:{job}/{sequence}")
            if self._service is not None:
                self._service.close()
            if self._store is not None:
                self._store.close()
        # A history warning takes _writer. Release it before waiting for the worker.
        if self._history is not None:
            self._history.close()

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
        """Ready-to-display rows from the last completed merge.

        A PEF practice shows its row across sessions in every session that read it; a
        session excluded from the practice shows its own row, marked with the reason.
        """
        with self._lock:
            rows = []
            for record in self._records.get(job_id, ()):
                number = record.practice_number
                reason = self._exclusion_reason_locked(number, job_id) if number is not None else None
                if reason is not None:
                    rows.append(dataclasses.replace(record, excluded_reason=reason))
                elif number is not None:
                    rows.append(self._practice_rows.get(number, record))
                else:
                    rows.append(record)
            return tuple(rows)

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
        """Readable name of a session with its local start, e.g. "Sessione 2 · 10/12/2026 10:42"."""
        with self._lock:
            ref = self._sessions.get(job_id)
        return ref.label if ref is not None else f"Sessione {job_id[:8]}"

    def set_correction(self, job_id: str, ndg: str, schema_key: str, value: Optional[str]) -> None:
        """Record the operator's value for one field of one practice (None = cleared).

        A PEF practice is corrected across sessions: the correction is a ledger event and
        the latest one wins in every session (ADR 0056).
        """
        self._require_operator()
        key = correction_key(ndg)
        if key is None:
            raise ValueError(f"NDG non leggibile: {ndg!r}")
        if schema_key not in CORRECTABLE_KEYS:
            raise ValueError(f"Il campo {schema_key!r} non è correggibile")
        cleaned = clean_correction(value)
        number = _pef_number(key)
        if number is not None:
            self._correct_practice(job_id, number, schema_key, cleaned, restore=False)
            return
        with self._writer:
            corrections = self.get_corrections(job_id)
            corrections.setdefault(key, {})[schema_key] = cleaned
            self._save_confirmed_edits(job_id, key, schema_key, corrections)
        self.practices_updated.emit(job_id)

    def clear_correction(self, job_id: str, ndg: str, schema_key: str) -> None:
        """Drop one correction, restoring the extracted value."""
        self._require_operator()
        key = correction_key(ndg)
        number = _pef_number(key)
        if number is not None and self._correct_practice(job_id, number, schema_key, None, restore=True):
            return
        with self._writer:
            by_ndg = self.get_corrections(job_id)
            fields = by_ndg.get(key or "", {})
            fields.pop(schema_key, None)
            if not fields:
                by_ndg.pop(key or "", None)
            self._save_confirmed_edits(job_id, key or "", schema_key, by_ndg)
        self.practices_updated.emit(job_id)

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

    def record_navigation_decision(self, job: str, ndg: str, page: str, action: str, sequence: int,
                                   *, reason: str | None = None) -> None:
        """Save a decision on one view, with its time, operator and reason.

        A mandatory view can be declared "Vista non disponibile" only with a reason; the
        declaration then covers it for the complete export of that practice (lead decision 1).
        """
        if action not in {"reopen", "skip", "restore"}:
            raise ValueError("Azione di navigazione non valida.")
        self._require_operator()
        text = clean_text(reason) if reason is not None else ""
        if action == "skip" and page in self._mandatory_views and not text:
            raise ValueError("Indica il motivo: la vista è obbligatoria per l'export completo della pratica.")
        with self._writer:
            decisions = self.navigation_decisions(job)
            decisions.append(dict(ndg=ndg, page=page, action=action, sequence=sequence, at=self._clock.stamp(),
                                  operator=self._operator, reason=text or None))
            self._write(f"navigation/{job}", json_bytes(decisions))
            with self._lock:
                self._navigation[job] = decisions
                number = _pef_number(ndg)
                holders = self._holders_locked(number) if number is not None else []
        for session in holders:
            self.practices_updated.emit(session)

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
        legacy = _legacy_records(records)
        outdated = bool(legacy and exported and (
            exported.removeprefix(_PARTIAL_EXPORT_PREFIX) != _fingerprint(legacy, labels)
            or (exported.startswith(_PARTIAL_EXPORT_PREFIX) and not (pending or unresolved))
        ))
        return ExportStatus(len(records), pending, outdated, unresolved)

    def export_workbook(self, job_id: str, path: str) -> int:
        """Write the session workbook of the rows without a PEF number and return their number."""
        return self.export_workbook_with_status(job_id, path).written

    def export_workbook_with_status(
        self, job_id: str, path: str,
    ) -> ExportReceipt:
        """Write the session workbook and report missing readings at snapshot time.

        Refused (ExportPendingError) while readings are in flight or to review: there is no
        partial export, not even in an emergency (ADR 0058).

        Exports from one snapshot and remembers *its* fingerprint, so a result that
        lands mid-export keeps the session marked as not exported. PEF practices leave
        only through export_practice() (ADR 0056): this workbook holds the legacy NDG rows.
        """
        self._require_operator()
        with self._lock:
            session_records = self._records.get(job_id, ())
            records = _legacy_records(session_records)
            if not records and session_records:
                raise ValueError("La sessione contiene solo pratiche PEF: esportale con Esporta pratica.")
            receipt = ExportReceipt(len(records), self._pending_frames_locked(job_id),
                                    len(self._unresolved.get(job_id, ())))
            if receipt.partial:
                if receipt.unresolved:
                    raise ExportPendingError("Ci sono letture da verificare in Coda. Controllale prima di esportare.")
                raise ExportPendingError("Ci sono nuove letture in sospeso. Attendi la fine dell'elaborazione.")
            labels = dict(self._column_labels)
        write_workbook(records, build_columns(labels), path)
        if self._export_only:
            return receipt
        fingerprint = _fingerprint(records, labels)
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
        """Sessions whose legacy NDG rows differ from their last export; PEF practices: unexported_practices()."""
        with self._lock:
            labels = dict(self._column_labels)
            snapshot = [
                (job_id, _legacy_records(records), self._exported.get(job_id), bool(self._unresolved.get(job_id)))
                for job_id, records in self._records.items()
            ]
        pending = []
        for job_id, records, exported, unresolved in snapshot:
            fingerprint = _fingerprint(records, labels)
            if fingerprint is not None and (fingerprint != exported or unresolved):
                pending.append(job_id)
        return pending

    # ------------------------------------------------------------------ Practices across sessions (ADR 0056, 0057)

    def practice_numbers(self) -> tuple[str, ...]:
        """PEF practices with at least one attributed reading, in numeric order."""
        with self._lock:
            numbers = {number for number in self._attributed if self._holders_locked(number)}
            numbers |= {number for number, ledger in self._ledgers.items() if ledger.grab_events()}
        return tuple(sorted(numbers, key=int))

    def practice_sessions(self, number: str) -> tuple[PracticeSession, ...]:
        """The sessions that read the practice, excluded ones included, in session order."""
        with self._lock:
            excluded = self._excluded_locked(number)
            return tuple(self._practice_session_locked(number, job, excluded.get(job))
                         for job in self._holders_locked(number))

    def practice_record(self, number: str) -> PracticeRecord | None:
        """The practice's row across the sessions that contribute to it."""
        with self._lock:
            return self._practice_rows.get(number)

    def practice_missing_views(self, number: str) -> tuple[str, ...]:
        """Mandatory views neither captured nor declared unavailable in any contributing session."""
        with self._lock:
            return self._views_locked(number, self._contributing_locked(number))[0]

    def practice_export_status(self, number: str) -> PracticeExportStatus:
        """What stands between the practice and its complete export, and the version it would get."""
        with self._lock:
            return self._export_status_locked(number)

    def practice_history(self, number: str) -> PracticeHistory:
        """The read-only history of the practice: versions, grabs, corrections, decisions, sessions."""
        with self._lock:
            return self._history_locked(number)

    def unexported_practices(self) -> tuple[str, ...]:
        """Practices whose row differs from their last written complete version, or that have none."""
        with self._lock:
            labels = dict(self._column_labels)
            numbers = []
            for number, record in self._practice_rows.items():
                if not has_content(record):
                    continue
                ledger = self._ledgers.get(number)
                last = ledger.last_written(KIND_COMPLETE) if ledger is not None else None
                if last is None or last.fingerprint != self._fingerprint_of(record, labels):
                    numbers.append(number)
        return tuple(sorted(numbers, key=int))

    def exclude_practice_session(self, number: str, job: str, reason: str) -> int:
        """Stop a session's readings contributing to the practice; returns the sessions still contributing."""
        return self._decide_session(number, job, reason, readmit=False)

    def readmit_practice_session(self, number: str, job: str, reason: str) -> int:
        """Let an excluded session contribute again (lead decision 2); returns the sessions contributing."""
        return self._decide_session(number, job, reason, readmit=True)

    def export_practice(self, number: str, directory: Path | str, *, emergency: bool = False) -> PracticeExportReceipt:
        """Write the next version of the practice: reserve it, write the file without overwriting, record the outcome.

        Refused (PracticeExportBlocked, nothing written) while the practice is not complete:
        there is no partial export, not even in an emergency (ADR 0058). The emergency export
        of a complete practice writes an unregistered copy (version None) when the store
        cannot record its version.
        """
        self._require_operator()
        directory = Path(directory)
        with self._writer:
            if self._closed:
                raise RuntimeError("Extraction pool has stopped accepting frames")
            with self._lock:
                record = self._practice_rows.get(number)
                if record is None:
                    raise ValueError(f"La pratica {number} non ha dati da esportare.")
                status = self._export_status_locked(number)
                ledger = self._ledgers.get(number) or PracticeLedger(number)
                slots = self._grab_slots_locked(number)
                contributing = self._contributing_locked(number)
                sessions = [self._sessions[job] for job in contributing]
                included = [(job, sequence) for job in contributing
                            for sequence, _ in self._absorbed[job].get(number, ())]
                columns = build_columns(self._column_labels)
            if not (status.complete or (emergency and status.complete_but_unrecordable)):
                raise PracticeExportBlocked(status)
            version = ledger.next_version()
            name = practice_file_name(number, version)
            if (directory / name).exists():
                raise FileExistsError(errno.EEXIST, f"Nella cartella esiste già {name}.", str(directory / name))
            at = self._clock.stamp()
            scratch = ledger.copy()
            grabs = scratch.plan_grabs(slots, at=at)
            scratch.apply(grabs)
            row = row_values(record)
            with self._lock:
                # With the grab numbers this export assigns: a reading closed by the operator is named by its own.
                decisions = self._history_locked(number, scratch).decisions
            reservation = scratch.plan_export(
                kind=KIND_COMPLETE, file=name, row=row,
                labels={column.schema_key: column.label for column in columns},
                fingerprint=practice_fingerprint(columns, row), sessions=sessions,
                grabs={g for job, sequence in included if (g := scratch.grab_number(job, sequence)) is not None},
                blockers=(), at=at, operator=self._operator,
                export_id=uuid.uuid4().hex, archive=self._archive_identity(), decisions=decisions,
            )
            try:
                self._write_many({**grabs.changes, **reservation.changes})
            except OSError:
                if not emergency:
                    raise
                unregistered = True
            else:
                unregistered = False
                with self._lock:
                    ledger.apply(grabs)
                    ledger.apply(reservation)
                    self._ledgers.setdefault(number, ledger)
                    if not self._grab_slots_locked(number):
                        self._unnumbered.discard(number)
                    sheet = version_sheet(self._history_locked(number), version)
                for event in grabs.events:
                    print(grab_log_line(number, event))
                print(reservation_log_line(number, reservation.events[0]))
        if unregistered:
            path = self._write_unregistered(number, directory, record, columns)
            return PracticeExportReceipt(number, None, KIND_COMPLETE, path, None, False)
        path = directory / name
        try:
            write_workbook([record], columns, str(path), version=sheet, overwrite=False)
        except Exception as exc:
            self._record_outcome(number, version, OUTCOME_FAILED, type(exc).__name__)
            raise
        recorded = self._record_outcome(number, version, OUTCOME_WRITTEN, None,
                                        hashlib.sha256(path.read_bytes()).hexdigest())
        return PracticeExportReceipt(number, version, reservation.events[0].export_kind, path,
                                     reservation.events[0].identical_to, recorded)

    def export_unregistered_copy(self, number: str, directory: Path | str) -> Path:
        """A copy of a complete practice without a version, only while the recovery store cannot record one.

        Refused (PracticeExportBlocked) when anything but the store keeps the practice incomplete (ADR 0058).
        """
        self._require_operator()
        with self._lock:
            if not self.recovery_problem:
                raise ValueError("L'archivio di recupero è scrivibile: esporta la pratica con una versione.")
            record = self._practice_rows.get(number)
            if record is None:
                raise ValueError(f"La pratica {number} non ha dati da esportare.")
            status = self._export_status_locked(number)
            columns = build_columns(self._column_labels)
        if not status.complete_but_unrecordable:
            raise PracticeExportBlocked(status)
        return self._write_unregistered(number, Path(directory), record, columns)

    # ------------------------------------------------------------------ cross-session state (under _lock)

    def _absorb_locked(self, job: str, number: str, sequence: int, row: dict) -> None:
        """The session's engine absorbed this reading into the practice."""
        self._absorbed[job].setdefault(number, []).append((sequence, row))
        self._attribute_locked(job, number, sequence)

    def _attribute_locked(self, job: str, number: str, sequence: int) -> None:
        """The reading belongs to the practice now; a practice it belonged to before keeps its grab number."""
        previous = self._slot_owner.get((job, sequence))
        if previous is not None and previous != number:
            self._attributed[previous].get(job, set()).discard(sequence)
        self._slot_owner[job, sequence] = number
        self._attributed[number].setdefault(job, set()).add(sequence)

    def _holders_locked(self, number: str) -> list[str]:
        """Sessions holding attributed readings of the practice, in session order."""
        jobs = [job for job, sequences in self._attributed.get(number, {}).items() if sequences]
        return sorted(jobs, key=lambda job: self._sessions[job].ordinal)

    def _excluded_locked(self, number: str) -> dict[str, str]:
        ledger = self._ledgers.get(number)
        return ledger.excluded_sessions() if ledger is not None else {}

    def _exclusion_reason_locked(self, number: str, job: str) -> str | None:
        return self._excluded_locked(number).get(job)

    def _contributing_locked(self, number: str) -> list[str]:
        excluded = self._excluded_locked(number)
        return [job for job in self._holders_locked(number) if job not in excluded]

    @staticmethod
    def _acquisition_stamp(stamp: str | None, session: SessionRef) -> str:
        """A capture or decision time in the stored form; the session start for records saved without one."""
        return utc_text(parse_stamp(stamp)) if stamp is not None else session.stamp

    def _refresh_practice_locked(self, number: str) -> None:
        """Rebuild the practice's row from every contributing session, with the corrections across sessions."""
        contributing = self._contributing_locked(number)
        readings = []
        for job in contributing:
            session = self._sessions[job]
            for sequence, row in self._absorbed[job].get(number, ()):
                rank = (self._acquisition_stamp(row.get("_captured_at"), session), session.ordinal, sequence)
                readings.append((rank, row))
        ledger = self._ledgers.get(number)
        legacy = [(self._sessions[job].ordinal, self._corrections.get(job, {}).get(f"{_PEF_PREFIX}{number}", {}))
                  for job in contributing]
        corrections = effective_corrections(legacy, ledger.correction_events() if ledger is not None else ())
        record = consolidate_practice(number, readings, corrections)
        if record is None:
            self._practice_rows.pop(number, None)
        else:
            self._practice_rows[number] = record

    def _reading_locked(self, job: str, sequence: int) -> dict:
        return self._results[job][sequence]

    def _reading_owners_locked(self, job: str, sequence: int) -> set[str]:
        """Practices a published reading belongs to: the one that absorbed it, else the one it was captured for
        and, for a conflict, the one read on screen too."""
        state = self._queue.state_of(job, sequence)
        owner = self._slot_owner.get((job, sequence))
        if owner is not None and any(sequence == seq for seq, _ in self._absorbed[job].get(owner, ())):
            return {owner}
        result = self._reading_locked(job, sequence)
        owners = {result.get("_capture_practice")}
        if state in {"conflict", "excluded"}:
            owners.add(result.get("_practice_number"))
        return {number for number in owners if number}

    def _grab_slots_locked(self, number: str) -> list[GrabSlot]:
        """Attributed readings of the practice without a grab number yet."""
        ledger = self._ledgers.get(number)
        slots = []
        for job, sequences in self._attributed.get(number, {}).items():
            session = self._sessions[job]
            for sequence in sorted(sequences):
                if ledger is not None and ledger.grab_number(job, sequence) is not None:
                    continue
                row = self._reading_locked(job, sequence)
                slots.append(GrabSlot(job=job, sequence=sequence, session=session.ordinal,
                                      page=row.get("_page_type") or None, captured_at=row.get("_captured_at"),
                                      operator=row.get("_operator"), legacy="_captured_at" not in row))
        return slots

    def _fingerprint_of(self, record: PracticeRecord, labels: Mapping[str, str]) -> str:
        return practice_fingerprint(build_columns(labels), row_values(record))

    def _pending_for_locked(self, number: str, contributing: Sequence[str], excluded: Mapping[str, str]) -> int:
        """Slots still in flight captured for the practice, or for no known practice in a session holding it."""
        return sum(1 for job, slots in self._in_flight_practice.items() if job not in excluded
                   for practice in slots.values()
                   if practice == number or (practice is None and job in contributing))

    def _unresolved_for_locked(self, number: str, contributing: Sequence[str], excluded: Mapping[str, str]) -> int:
        """Readings to review owned by the practice, or by no known practice in a session holding it."""
        return sum(1 for job, slots in self._unresolved.items() if job not in excluded
                   for sequence in slots if self._reading_concerns_locked(number, job, sequence, contributing))

    def _reading_concerns_locked(self, number: str, job: str, sequence: int, sessions: Collection[str]) -> bool:
        """Whether a reading counts for the practice: it owns it, or it has no known practice and its
        session holds the practice. A reading to review blocks those practices; closing it is their history."""
        owners = self._reading_owners_locked(job, sequence)
        return number in owners or (not owners and job in sessions)

    def _views_locked(self, number: str, contributing: Sequence[str]) -> tuple[tuple[str, ...], tuple[str, ...], bool]:
        """(missing mandatory views, views declared unavailable, catalog missing) folded across sessions."""
        if not self._mandatory_views:
            return (), (), self._pages is None and self._workflow_has_steps
        events = []
        key = f"{_PEF_PREFIX}{number}"
        for job in contributing:
            session = self._sessions[job]
            for sequence, row in self._absorbed[job].get(number, ()):
                if counts_as_view_capture(row):
                    order = (self._acquisition_stamp(row.get("_captured_at"), session), session.ordinal, sequence, 0)
                    events.append(ViewEvent(order, row["_page_type"], "capture"))
            for decision in self._navigation.get(job, ()):
                if (isinstance(decision, dict) and decision.get("ndg") == key
                        and decision.get("action") in {"reopen", "skip", "restore"}):
                    order = (self._acquisition_stamp(decision.get("at"), session), session.ordinal,
                             decision["sequence"], 1)
                    events.append(ViewEvent(order, decision["page"], decision["action"], decision.get("reason")))
        return (missing_mandatory_views(self._mandatory_views, events),
                declared_mandatory_views(self._mandatory_views, events), False)

    def _identity_conflict_locked(self, number: str,
                                  contributing: Sequence[str]) -> tuple[tuple[str, tuple[SessionRef, ...]], ...]:
        """Different NDGs read for the same practice number by the contributing sessions."""
        by_ndg: dict[str, list[SessionRef]] = {}
        for job in contributing:
            row = next((record for record in self._records.get(job, ()) if record.practice_number == number), None)
            if row is not None and row.ndg:
                by_ndg.setdefault(row.ndg, []).append(self._sessions[job])
        if len(by_ndg) < 2:
            return ()
        return tuple((ndg, tuple(refs)) for ndg, refs in sorted(by_ndg.items(), key=lambda item: item[1][0].ordinal))

    def _export_status_locked(self, number: str) -> PracticeExportStatus:
        ledger = self._ledgers.get(number)
        excluded = self._excluded_locked(number)
        contributing = self._contributing_locked(number)
        missing, declared, catalog_missing = self._views_locked(number, contributing)
        key = f"{_PEF_PREFIX}{number}"
        drafts = tuple(self._sessions[job] for job in contributing if (self._drafts.get(job) or {}).get("ndg") == key)
        record = self._practice_rows.get(number)
        fingerprint = self._fingerprint_of(record, self._column_labels) if record is not None else None
        next_version = ledger.next_version() if ledger is not None else 1
        last = ledger.last_written(KIND_COMPLETE) if ledger is not None else None
        return PracticeExportStatus(
            number,
            pending=self._pending_for_locked(number, contributing, excluded),
            unresolved=self._unresolved_for_locked(number, contributing, excluded),
            missing_views=missing,
            identity_conflict=self._identity_conflict_locked(number, contributing),
            draft_sessions=drafts,
            store_problem=bool(self.recovery_problem),
            catalog_missing=catalog_missing,
            next_version=next_version,
            file_name=practice_file_name(number, next_version),
            identical_to=(ledger.identical_version(fingerprint)
                          if ledger is not None and fingerprint is not None else None),
            exported=last is not None and last.fingerprint == fingerprint,
            declared_unavailable=declared,
            excluded_sessions=tuple((self._sessions[job], reason) for job, reason in excluded.items()
                                    if job in self._sessions),
            contradicted=self._contradicted_locked(number, ledger, contributing),
        )

    def _contradicted_locked(self, number: str, ledger: PracticeLedger | None,
                             contributing: Sequence[str]) -> tuple[str, ...]:
        if ledger is None or not ledger.correction_events():
            return ()
        readings = [(self._acquisition_stamp(row.get("_captured_at"), self._sessions[job]), row.get("fields") or {})
                    for job in contributing for _, row in self._absorbed[job].get(number, ())]
        labels = {column.schema_key: column.label for column in build_columns(self._column_labels)}
        return tuple(labels.get(key, key) for key in contradicted_corrections(ledger.correction_events(), readings))

    def _practice_session_locked(self, number: str, job: str, excluded_reason: str | None) -> PracticeSession:
        absorbed = self._absorbed[job].get(number, [])
        captured = sorted(self._acquisition_stamp(row["_captured_at"], self._sessions[job])
                          for _, row in absorbed if row.get("_captured_at") is not None)
        row = next((record for record in self._records.get(job, ()) if record.practice_number == number), None)
        return PracticeSession(self._sessions[job], row.ndg if row is not None else None, len(absorbed),
                               captured[0] if captured else None, captured[-1] if captured else None,
                               excluded_reason)

    def _history_locked(self, number: str, ledger: PracticeLedger | None = None) -> PracticeHistory:
        """The practice's history; `ledger` replaces the committed one while an export is being planned."""
        if ledger is None:
            ledger = self._ledgers.get(number) or PracticeLedger(number)
        excluded = ledger.excluded_sessions()
        jobs = set(self._holders_locked(number))
        for event in ledger.events:
            jobs.update(job for job, _, _ in getattr(event, "sessions", ()))
            if getattr(event, "job", None) is not None:
                jobs.add(event.job)
        sessions = [self._practice_session_locked(number, job, excluded.get(job))
                    for job in sorted(jobs & self._sessions.keys(), key=lambda item: self._sessions[item].ordinal)]
        outcomes = {
            (event.job, event.sequence): grab_outcome(
                self._queue.state_of(event.job, event.sequence), number=number,
                owner=self._slot_owner.get((event.job, event.sequence)), session_excluded=event.job in excluded)
            for event in ledger.grab_events()
        }
        key = f"{_PEF_PREFIX}{number}"
        decisions = [
            ViewDecision(at=decision.get("at"), job=job, page=decision["page"], action=decision["action"],
                         reason=decision.get("reason"), operator=decision.get("operator"))
            for job, entries in self._navigation.items() for decision in entries
            if isinstance(decision, dict) and decision.get("ndg") == key
            and decision.get("action") in {"reopen", "skip", "restore"}
        ]
        exclusions = [
            ReadingExclusion(at=self._exclusion_records[job].get(sequence, (None, None))[0], job=job,
                             sequence=sequence, reason=reason,
                             operator=self._exclusion_records[job].get(sequence, (None, None))[1])
            for job, readings in self._review_exclusions.items() for sequence, reason in readings.items()
            if self._reading_concerns_locked(number, job, sequence, jobs)
        ]
        exclusions += [
            ReadingExclusion(at=at, job=job, sequence=sequence, reason=reason, operator=operator, accepted=True)
            for job, readings in self._acceptances.items() for sequence, (reason, at, operator) in readings.items()
            if self._reading_concerns_locked(number, job, sequence, jobs)
        ]
        return build_history(ledger, sessions, grab_outcomes=outcomes, view_decisions=decisions,
                             reading_exclusions=exclusions)

    # ------------------------------------------------------------------ ledger writes (under _writer)

    def _number_grabs(self, numbers: Iterable[str]) -> None:
        """Give the attributed readings of `numbers` their grab numbers: plan, one commit, apply, log.

        A failed commit leaves them for the next publish or export; nothing is applied.
        """
        plans: list[tuple[PracticeLedger, Planned]] = []
        with self._lock:
            for number in sorted(set(numbers) | self._unnumbered, key=int):
                slots = self._grab_slots_locked(number)
                if slots:
                    ledger = self._ledgers.get(number) or PracticeLedger(number)
                    plans.append((ledger, ledger.plan_grabs(slots, at=self._clock.stamp())))
        if not plans:
            return
        migration = self._migration
        if migration is not None and not migration.snapshot_taken and self._store is not None:
            migration.snapshot_taken = True
            self._snapshot_before_migration()
        try:
            self._write_many({key: data for _, plan in plans for key, data in plan.changes.items()})
        except (OSError, RuntimeError):
            with self._lock:
                self._unnumbered.update(plan.number for _, plan in plans)
            return
        with self._lock:
            for ledger, plan in plans:
                ledger.apply(plan)
                self._ledgers.setdefault(plan.number, ledger)
                self._unnumbered.discard(plan.number)
        for _, plan in plans:
            for event in plan.events:
                print(grab_log_line(plan.number, event))
                if migration is not None:
                    migration.sessions.add(event.job)
                    migration.practices.add(plan.number)
                    migration.grabs += 1

    def _snapshot_before_migration(self) -> None:
        """One verified historical copy of the store as the earlier build left it, before any numbering."""
        from recovery_history import create_snapshot
        try:
            create_snapshot(self._store.primary_path, self._store.replica_directory)
        except Exception:  # noqa: BLE001 - the numbering goes on; the copy is a safety net
            print(MIGRATION_SNAPSHOT_FAILED)

    def _correct_practice(self, job: str, number: str, field: str, new: str | None, *, restore: bool) -> bool:
        """Record a correction (or a restore) of the practice row as a ledger event, with the draft cleared.

        Returns False for a restore of a field that holds no correction: nothing to record.
        """
        if self._export_only:
            raise RuntimeError("L'archivio è aperto per la sola esportazione.")
        with self._writer:
            with self._lock:
                if self._exclusion_reason_locked(number, job) is not None:
                    raise ValueError(f"La {self._sessions[job].label} è esclusa dalla pratica {number}: "
                                     "le sue celle non sono modificabili.")
                record = self._practice_rows.get(number)
                if record is None:
                    raise ValueError(f"La pratica {number} non ha una riga da correggere.")
                shown = record.fields[field]
                if restore and not shown.get("corrected"):
                    return False
                old = _text_of(shown.get("value"))
                if restore:
                    new = _text_of(shown.get("original_value"))
                ledger = self._ledgers.get(number) or PracticeLedger(number)
                draft = self._drafts.get(job)
                clears_draft = draft is not None and (draft["ndg"], draft["key"]) == (f"{_PEF_PREFIX}{number}", field)
                corrections = self._corrections_locked(job)
            planned = ledger.plan_correction(job, field, old, new, restore=restore, at=self._clock.stamp(),
                                             operator=self._operator)
            changes: dict[str, bytes | None] = dict(planned.changes)
            if clears_draft:
                changes[f"edits/{job}"] = json_bytes({"corrections": corrections, "draft": None})
            self._write_many(changes)
            with self._lock:
                ledger.apply(planned)
                self._ledgers.setdefault(number, ledger)
                if clears_draft:
                    self._drafts.pop(job, None)
                self._refresh_practice_locked(number)
                holders = self._holders_locked(number)
            print(correction_log_line(number, planned.events[0]))
        for session in holders:
            self.practices_updated.emit(session)
        return True

    def _decide_session(self, number: str, job: str, reason: str, *, readmit: bool) -> int:
        """Exclude a session from the practice, or readmit it, as one ledger event."""
        if self._export_only:
            raise RuntimeError("L'archivio è aperto per la sola esportazione.")
        self._require_operator()
        with self._writer:
            with self._lock:
                if job not in self._holders_locked(number):
                    raise ValueError(f"La sessione indicata non contiene la pratica {number}.")
                ledger = self._ledgers.get(number) or PracticeLedger(number)
                session = self._sessions[job]
            plan = (ledger.plan_session_readmission if readmit else ledger.plan_session_exclusion)(
                job, reason, at=self._clock.stamp(), operator=self._operator)
            self._write_many(plan.changes)
            with self._lock:
                ledger.apply(plan)
                self._ledgers.setdefault(number, ledger)
                self._refresh_practice_locked(number)
                holders = self._holders_locked(number)
                contributing = len(self._contributing_locked(number))
            event = plan.events[0]
            print(readmission_log_line(number, event, session) if readmit
                  else exclusion_log_line(number, event, session))
        for holder in holders:
            self.practices_updated.emit(holder)
        return contributing

    def _archive_identity(self) -> str | None:
        try:
            return self._store.identity if self._store is not None else None
        except Exception:
            return None

    def _record_outcome(self, number: str, version: int, status: str, error: str | None,
                        sha256: str | None = None) -> bool:
        """Commit whether the reserved version's file was written, with its SHA-256; False when the store refused it."""
        with self._writer:
            with self._lock:
                ledger = self._ledgers[number]
            plan = ledger.plan_outcome(version, status=status, error=error, at=self._clock.stamp(),
                                       operator=self._operator, sha256=sha256)
            try:
                self._write_many(plan.changes)
            except (OSError, RuntimeError):
                return False
            with self._lock:
                ledger.apply(plan)
                holders = self._holders_locked(number)
            print(outcome_log_line(number, plan.events[0]))
        for session in holders:
            self.practices_updated.emit(session)
        return True

    def _write_unregistered(self, number: str, directory: Path, record: PracticeRecord,
                            columns: Sequence[ColumnSpec]) -> Path:
        """A copy of a complete practice the store could not record: no version, marked NON REGISTRATA."""
        path = directory / practice_file_name(number, None, at=datetime.now(timezone.utc))
        write_workbook([record], columns, str(path), ExportNotice(unregistered=True), overwrite=False)
        print(f"[VERSIONE] pratica {number} copia non registrata · {path.name}")
        self._remember_unregistered(number, path)
        return path

    def _remember_unregistered(self, number: str, path: Path) -> None:
        """A memo beside the store, without field values, recorded in the ledger at the next start."""
        if self._recovery_dir is None:
            return
        memo = {"number": number, "file": path.name, "written_at": self._clock.stamp(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "operator": self._operator}
        directory = self._recovery_dir / UNREGISTERED_MEMOS
        try:
            directory.mkdir(mode=0o700, exist_ok=True)
            (directory / f"{uuid.uuid4().hex}.json").write_text(json.dumps(memo), encoding="utf-8")
        except OSError as exc:
            print(f"[VERSIONE] promemoria della copia non registrata non salvato: {type(exc).__name__}")
